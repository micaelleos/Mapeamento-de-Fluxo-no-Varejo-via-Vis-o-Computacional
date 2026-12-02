"""Serviço da loja: lê as câmeras (NVR ou arquivos), roda o pipeline e publica os metadados.

    varejo-processador --config configs/scene_071_nvr.yaml
"""
from __future__ import annotations

import argparse
import logging
import signal
import time

from .. import __version__
from ..config import carregar_config
from ..fontes import FonteAoVivo, criar_fonte
from ..mensagens import msg_cena, msg_instante, msg_status, topico
from ..pipeline import Processador
from ..publicador import criar_publicador

log = logging.getLogger("varejo.processador")


def executar(cfg: dict, max_instantes: int | None = None) -> dict:
    loja = cfg["loja"]
    base = cfg["saida"]["mqtt"]["topico_base"]
    sessao = int(time.time())
    processador = Processador(cfg)
    publicador = criar_publicador(cfg)
    fonte = criar_fonte(cfg)
    parar = {"sim": False}

    def _sinal(*_):
        log.info("Encerrando...")
        parar["sim"] = True
        fonte.parar()

    for s in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(s, _sinal)
        except ValueError:  # fora da thread principal (ex.: testes)
            pass

    latencias, n, ultimo_status = [], 0, time.time()

    def _publicar_status(cameras_vistas):
        saude = fonte.saude() if isinstance(fonte, FonteAoVivo) else \
            {c: {"conectado": c in cameras_vistas} for c in processador.cameras}
        publicador.publicar(topico(base, loja, "status"),
                            msg_status(loja, sessao, time.time(), latencias[-200:], n, saude,
                                       getattr(processador.detector, "nome", "?"), publicador.pendentes()))

    r = None
    log.info("Loja %s · %d câmeras · fonte %s · detector %s · v%s", loja, len(processador.cameras),
             cfg["fonte"]["tipo"], getattr(processador.detector, "nome", "?"), __version__)
    try:
        for instante in fonte:
            if parar["sim"]:
                break
            if n == 0:
                cena = processador.preparar(instante)
                cams_info = [{"cam_id": c, "canal": k.get("canal")} for c, k in
                             zip(processador.cameras, cfg["cameras"])]
                publicador.publicar(topico(base, loja, "cena"),
                                    msg_cena(loja, instante.ts, cena["limites"], cena["zonas"],
                                             cena["planta"], cams_info), retain=True)
            r = processador.processar(instante)
            publicador.publicar(topico(base, loja, "instante"),
                                msg_instante(loja, sessao, r.ts, r.pessoas, len(r.deteccoes), r.cameras, r.lat_ms))
            latencias.append(r.lat_ms)
            n += 1
            if time.time() - ultimo_status >= cfg["saida"]["status_cada_s"]:
                _publicar_status(r.cameras)
                log.info("%d instantes · %d pessoas agora · latência média %.0f ms · %d pendentes no buffer",
                         n, len(r.pessoas), sum(latencias[-50:]) / len(latencias[-50:]), publicador.pendentes())
                ultimo_status = time.time()
            if max_instantes and n >= max_instantes:
                break
    finally:
        fonte.parar()
        if n:
            _publicar_status(r.cameras if r else [])   # status final, mesmo em execuções curtas
        publicador.fechar(timeout_s=15)
    return {"instantes": n, "latencia_media_ms": sum(latencias) / max(len(latencias), 1)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Processador de vídeo da loja (YOLO → planta → nuvem)")
    ap.add_argument("--config", required=True)
    ap.add_argument("--max-instantes", type=int, default=None, help="para depois de N instantes (testes)")
    ap.add_argument("--saida", choices=["mqtt", "jsonl"], default=None, help="sobrescreve saida.tipo")
    ap.add_argument("--mqtt-host", default=None)
    ap.add_argument("--log", default="INFO")
    a = ap.parse_args(argv)
    logging.basicConfig(level=a.log, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    extra = {}
    if a.saida:
        extra.setdefault("saida", {})["tipo"] = a.saida
    if a.mqtt_host:
        extra.setdefault("saida", {}).setdefault("mqtt", {})["host"] = a.mqtt_host
    resumo = executar(carregar_config(a.config, extra), a.max_instantes)
    log.info("Fim: %s", resumo)


if __name__ == "__main__":
    main()
