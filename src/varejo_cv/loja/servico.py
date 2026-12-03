"""Servidor da loja: lê os vídeos/câmeras, detecta pessoas e publica por MQTT (contrato v2).

    varejo-loja --config servidor_loja/config_exemplo.yaml

Publica em ``varejo/{loja}/``: ``cena`` (retida, início de cada sessão), ``deteccoes`` (1 por instante),
``status`` (a cada 5 s, também pausado) e ``conexao`` (online/offline, com Last Will). Assina
``comando`` (retido): ``ligada=false`` encerra a sessão; ``ligada=true`` abre uma sessão nova.
"""
from __future__ import annotations

import argparse
import json
import logging
import signal
import threading
import time
from collections import deque

import numpy as np

from .. import __version__
from ..config import carregar_config
from ..deteccao import criar_detector
from ..fontes import criar_fonte
from ..mensagens import ler_comando, msg_cena_loja, msg_deteccoes, msg_status_loja, topico
from .recursos import dispositivo_detector, medir_recursos

log = logging.getLogger("varejo.loja")
JANELA_METRICAS_S = 30.0


class ServidorLoja:
    def __init__(self, cfg: dict, publicador=None, detector=None, relogio=time.time):
        self.cfg, self.relogio = cfg, relogio
        self.loja = cfg["loja"]
        self.base = cfg["saida"]["mqtt"]["topico_base"]
        self.opc = cfg["loja_servidor"]
        if publicador is None:
            from ..publicador import PublicadorMQTT
            publicador = PublicadorMQTT(buffer=cfg["saida"]["buffer"],
                                        ultima_vontade=(self.t("conexao"), "offline"),
                                        online_ao_conectar=(self.t("conexao"), "online"),
                                        **cfg["saida"]["mqtt"])
        self.pub = publicador
        self.detector = detector if detector is not None else criar_detector(cfg)
        self.modelo = getattr(self.detector, "nome", cfg["detector"].get("modelo", "?"))
        self.dispositivo = dispositivo_detector(cfg)
        self.ligada = True
        self.recebeu_comando = threading.Event()
        self.estado = "preparando"
        self.erro: str | None = None
        self.sessao: int | None = None
        self.inicio = relogio()
        self.instantes = 0
        self._metricas: deque = deque()                  # (t, lat_ms)
        self._frames: dict[str, deque] = {}               # cam → tempos de frame
        self._frames_total: dict[str, int] = {}
        self._parar = threading.Event()
        self._fonte = None
        self.pub.assinar(self.t("comando"), self._ao_comando)

    def t(self, tipo: str) -> str:
        return topico(self.base, self.loja, tipo)

    # ---------------------------------------------------------------- comando
    def _ao_comando(self, _topico: str, texto: str):
        try:
            self.ligada = ler_comando(json.loads(texto))
            log.info("Comando recebido: %s", "retomar" if self.ligada else "pausar")
        except Exception:
            log.warning("Comando inválido ignorado: %r", texto[:200])
        self.recebeu_comando.set()

    # ---------------------------------------------------------------- status
    def mensagem_status(self) -> dict:
        agora = self.relogio()
        while self._metricas and self._metricas[0][0] < agora - JANELA_METRICAS_S:
            self._metricas.popleft()
        lat = np.array([m[1] for m in self._metricas]) if self._metricas else np.array([])
        janela = min(JANELA_METRICAS_S, max(agora - self.inicio, 1e-6))
        cameras = {}
        for cam, tempos in self._frames.items():
            while tempos and tempos[0] < agora - JANELA_METRICAS_S:
                tempos.popleft()
            cameras[cam] = {"fps": round(len(tempos) / janela, 2), "frames": self._frames_total.get(cam, 0),
                            "conectada": bool(tempos and agora - tempos[-1] <= 5.0)}
        return msg_status_loja(
            sessao=self.sessao, ts=round(agora, 3), estado=self.estado, erro=self.erro,
            uptime_s=round(agora - self.inicio, 1), versao=__version__, modelo=self.modelo,
            dispositivo=self.dispositivo, fps=round(len(lat) / janela, 2),
            lat_ms_media=round(float(lat.mean()), 1) if len(lat) else None,
            lat_ms_p95=round(float(np.percentile(lat, 95)), 1) if len(lat) else None,
            instantes=self.instantes, cameras=cameras, pendentes=self.pub.pendentes(),
            recursos=medir_recursos())

    def publicar_status(self):
        try:
            self.pub.publicar_direto(self.t("status"), self.mensagem_status(), retain=False, qos=0)
        except Exception:
            log.exception("Falha ao publicar o status")

    def _laco_status(self):
        while not self._parar.wait(float(self.opc["status_cada_s"])):
            self.publicar_status()

    # ---------------------------------------------------------------- sessão
    def rodar_sessao(self, max_instantes: int | None = None) -> str:
        """Uma sessão: nova fonte, cena, detecções. Retorna 'pausada', 'parada', 'limite' ou 'fim'."""
        self.sessao = int(self.relogio() * 1000)
        self.estado, self.erro = "preparando", None
        cfg = dict(self.cfg, fonte=dict(self.cfg["fonte"], relogio_inicio=None))   # ts0 = agora
        fonte = criar_fonte(cfg)
        self._fonte = fonte
        log.info("Sessão %s iniciada (%d câmeras, detector %s em %s)", self.sessao, len(cfg["cameras"]),
                 self.modelo, self.dispositivo)
        motivo = "fim"
        try:
            primeira = True
            for inst in fonte:
                if self._parar.is_set():
                    motivo = "parada"
                    break
                if not self.ligada:
                    motivo = "pausada"
                    break
                if primeira:
                    frames = {p.cam_id: p.frame for p in inst.pacotes}
                    self.pub.publicar(self.t("cena"), msg_cena_loja(
                        self.sessao, inst.ts, self.cfg["cameras"], frames, self.opc["jpg_lado_max"],
                        self.opc["jpg_qualidade"]), retain=True)
                    self.estado, primeira = "processando", False
                t0 = time.perf_counter()
                det = self.detector(inst.pacotes)
                lat_ms = (time.perf_counter() - t0) * 1000
                cams = [p.cam_id for p in inst.pacotes]
                self.pub.publicar(self.t("deteccoes"), msg_deteccoes(self.sessao, inst.ts, cams, det, lat_ms))
                agora = self.relogio()
                self._metricas.append((agora, lat_ms))
                for c in cams:
                    self._frames.setdefault(c, deque()).append(agora)
                    self._frames_total[c] = self._frames_total.get(c, 0) + 1
                self.instantes += 1
                if max_instantes and self.instantes >= max_instantes:
                    motivo = "limite"
                    break
        finally:
            fonte.parar()
            self._fonte = None
        log.info("Sessão %s encerrada: %s (%d instantes no total)", self.sessao, motivo, self.instantes)
        return motivo

    def executar(self, max_instantes: int | None = None, espera_comando_s: float = 3.0):
        """Laço principal: obedece ao comando retido, abre/fecha sessões, publica status."""
        th = threading.Thread(target=self._laco_status, daemon=True, name="loja-status")
        th.start()
        self.recebeu_comando.wait(espera_comando_s)       # comando retido chega logo após conectar
        try:
            while not self._parar.is_set():
                if not self.ligada:
                    if self.estado != "pausada":
                        self.estado, self.sessao = "pausada", None
                        self.publicar_status()
                    self._parar.wait(1.0)
                    continue
                try:
                    motivo = self.rodar_sessao(max_instantes)
                except Exception as e:
                    log.exception("Erro na sessão")
                    self.estado, self.erro = "erro", f"{type(e).__name__}: {e}"
                    self.publicar_status()
                    self._parar.wait(float(self.opc["espera_erro_s"]))
                    continue
                if motivo in ("limite", "parada", "fim"):
                    if motivo == "fim":
                        log.info("Os vídeos terminaram (use fonte.repetir: true para demo contínua)")
                    break
        finally:
            self._parar.set()
            self.estado = "pausada"
            self.publicar_status()
            self.pub.publicar_direto(self.t("conexao"), "offline", retain=True, qos=1)
            self.pub.fechar(timeout_s=15)
        return {"instantes": self.instantes}

    def parar(self):
        self._parar.set()
        if self._fonte is not None:
            self._fonte.parar()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Servidor da loja: vídeos → YOLO → MQTT")
    ap.add_argument("--config", required=True)
    ap.add_argument("--mqtt-host", default=None)
    ap.add_argument("--max-instantes", type=int, default=None, help="para depois de N instantes (testes)")
    ap.add_argument("--log", default="INFO")
    a = ap.parse_args(argv)
    logging.basicConfig(level=a.log, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    extra = {"saida": {"mqtt": {"host": a.mqtt_host}}} if a.mqtt_host else {}
    servidor = ServidorLoja(carregar_config(a.config, extra))

    def _sinal(*_):
        log.info("Encerrando...")
        servidor.parar()

    for s in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(s, _sinal)
        except ValueError:
            pass
    log.info("Fim: %s", servidor.executar(a.max_instantes))


if __name__ == "__main__":
    main()
