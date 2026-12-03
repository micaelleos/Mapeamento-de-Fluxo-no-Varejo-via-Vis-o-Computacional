"""Estado em memória do backend, por loja.

Recebe as mensagens da loja (contrato v2, specs/001-backend-ingestao-loja/contracts/mqtt.md):

- ``cena``: resoluções e um frame por câmera → escala as calibrações, define limites, zonas e planta;
- ``deteccoes``: pés em pixels → projeção, fusão, rastreamento (``Processador.processar_deteccoes``);
- ``status`` / ``conexao``: saúde do servidor da loja.

Mantém o "ao vivo", o buffer do minuto (gravado no repositório a cada virada de minuto) e o status.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import logging
import threading
import time
from collections import deque

import cv2
import numpy as np
import pandas as pd

from ..analytics import zonas_em_grade
from ..calibracao import CameraCalib, calib_de_armazenada, calib_para_dict, carregar_calibracoes, normalizar_cam_id
from ..mensagens import _checar_versao, ler_cena_loja, ler_deteccoes
from ..pipeline import Processador
from .repositorio import Repositorio

log = logging.getLogger(__name__)

# Parâmetros de análise editáveis pelo site: nome → (seção, chave no cfg, mínimo, máximo).
# Faixas em data-model.md (Loja.parametros).
PARAMETROS = {
    "fusao_dist_m": ("fusao", "dist_m", 0.2, 3.0),
    "vel_parado_m_s": ("analytics", "vel_parado_m_s", 0.05, 2.0),
    "permanencia_min_s": ("analytics", "permanencia_min_s", 0.5, 60.0),
    "janela_vel_s": ("analytics", "janela_vel_s", 0.5, 10.0),
    "min_pontos_trilha": ("analytics", "min_pontos_trilha", 1, 50),
    "res_grade_m": ("analytics", "res_grade_m", 0.1, 1.0),
    "sigma_m": ("analytics", "sigma_m", 0.0, 2.0),
}
PLANTA_MAX_BYTES = 300_000          # data-model.md, Loja.planta_jpg_b64
MINUTO_MAX_BYTES = 900_000          # margem sob o limite de 1 MB do documento do Firestore
TRACK_SESSAO = 100_000              # track_id_global = sessao * TRACK_SESSAO + id (sessões não colidem)


def parametros_padrao(cfg: dict) -> dict:
    return {nome: cfg[sec][chave] for nome, (sec, chave, _, _) in PARAMETROS.items()}


def validar_parametros(valores: dict, atuais: dict) -> dict:
    """Mantém o valor atual (com aviso) para nomes desconhecidos ou fora da faixa."""
    saida = dict(atuais)
    for nome, v in (valores or {}).items():
        if nome not in PARAMETROS:
            log.warning("Parâmetro desconhecido ignorado: %s", nome)
            continue
        _, _, lo, hi = PARAMETROS[nome]
        try:
            v = float(v)
        except (TypeError, ValueError):
            log.warning("Parâmetro %s inválido: %r", nome, v)
            continue
        if not lo <= v <= hi:
            log.warning("Parâmetro %s fora da faixa [%s, %s]: %s", nome, lo, hi, v)
            continue
        saida[nome] = int(v) if nome == "min_pontos_trilha" else v
    return saida


def validar_zonas(zonas) -> dict | None:
    """``None`` = usar o padrão (YAML ou grade automática). data-model.md, Loja.zonas."""
    if zonas in (None, "auto", {}):
        return None
    if not isinstance(zonas, dict):
        raise ValueError("zonas precisa ser um mapa nome → [x0, x1, y0, y1]")
    saida = {}
    for nome, r in zonas.items():
        if not isinstance(r, (list, tuple)) or len(r) != 4:
            raise ValueError(f"Zona {nome}: esperado [x0, x1, y0, y1]")
        x0, x1, y0, y1 = map(float, r)
        if not (x0 < x1 and y0 < y1):
            raise ValueError(f"Zona {nome}: precisa de x0 < x1 e y0 < y1")
        saida[str(nome)] = [x0, x1, y0, y1]
    return saida


def config_versao(cfg_loja: dict) -> str:
    """Hash curto do que muda a análise (zonas, parâmetros, câmeras ativas e calibrações)."""
    cams = {c: {"ativa": d.get("ativa", True), "calibracao": d.get("calibracao")}
            for c, d in (cfg_loja.get("cameras") or {}).items()}
    base = json.dumps({"z": cfg_loja.get("zonas"), "p": cfg_loja.get("parametros"), "c": cams},
                      sort_keys=True, default=str)
    return hashlib.sha1(base.encode()).hexdigest()[:8]


def _jpg_b64(img_bgr: np.ndarray, limite=PLANTA_MAX_BYTES) -> str | None:
    for q in (85, 70, 55, 40, 25):
        ok, jpg = cv2.imencode(".jpg", img_bgr, [cv2.IMWRITE_JPEG_QUALITY, q])
        if ok and len(jpg) * 4 / 3 <= limite:
            return base64.b64encode(jpg.tobytes()).decode("ascii")
    return None


class EstadoLoja:
    def __init__(self, loja: str, cfg: dict, repo: Repositorio, relogio=time.time,
                 calibs_config: dict[str, CameraCalib] | None = None):
        self.loja, self.cfg, self.repo, self.relogio = loja, cfg, repo, relogio
        self.b = cfg["backend"]
        self.lock = threading.RLock()
        # sessão e processamento
        self.sessao: int | None = None
        self.ultimo_ts: float | None = None
        self.proc: Processador | None = None
        self.resolucoes: dict[str, tuple[int, int]] = {}
        self.frames_cena: dict[str, np.ndarray] = {}
        self.canais: dict = {}
        self.fila_pre_cena: deque = deque(maxlen=int(self.b["fila_pre_cena"]))
        self.limites = None
        self.zonas: dict = {}
        # ao vivo
        self.ao_vivo: dict = {"ts": None, "sessao": None, "pessoas": []}
        self.trilhas: dict[int, deque] = {}
        # histórico do minuto corrente
        self.buffer: dict | None = None
        # status da loja
        self.status_ultimo: dict | None = None
        self.historico: deque = deque(maxlen=int(self.b["historico_status"]))
        self.conexao: str | None = None
        self.ultimo_contato_ts: float | None = None
        self._ultimo_persist_status = 0.0
        # configuração (YAML + repositório)
        self.calibs_config = calibs_config if calibs_config is not None else self._calibs_do_yaml()
        self.calibs_armazenadas: dict[str, CameraCalib] = {}
        self.cameras_inativas: set[str] = set()
        self.parametros = parametros_padrao(cfg)
        self.zonas_config = validar_zonas(cfg.get("zonas"))
        self.versao = ""
        self.cache: dict = {}
        remoto = repo.config(loja)
        self._aplicar_config(remoto)
        if remoto.get("limites"):
            self.limites = tuple(map(float, remoto["limites"]))
        if remoto.get("status_loja"):
            self.status_ultimo = dict(remoto["status_loja"], provisorio=True)
            self.ultimo_contato_ts = remoto["status_loja"].get("ts")
            self.conexao = "offline" if remoto["status_loja"].get("online") is False else None
        repo.observar_config(loja, self._ao_mudar_config)

    def _calibs_do_yaml(self) -> dict[str, CameraCalib]:
        c = self.cfg.get("calibracao") or {}
        if (c.get("formato", "nvidia") == "nvidia" and c.get("arquivo")) or \
                (c.get("formato") == "homografias" and c.get("diretorio")):
            try:
                return carregar_calibracoes(c)
            except Exception:
                log.exception("Não foi possível ler a calibração da configuração")
        return {}

    # ---------------------------------------------------------------- configuração
    def _aplicar_config(self, remoto: dict) -> bool:
        """Aplica zonas, parâmetros, câmeras ativas e calibrações. Retorna True se mudou a geometria."""
        self.parametros = validar_parametros(remoto.get("parametros"), parametros_padrao(self.cfg))
        try:
            self.zonas_config = validar_zonas(remoto.get("zonas")) or validar_zonas(self.cfg.get("zonas"))
        except ValueError as e:
            log.warning("Zonas inválidas na configuração da loja %s: %s (mantidas as anteriores)", self.loja, e)
        cams = remoto.get("cameras") or {}
        self.cameras_inativas = {normalizar_cam_id(c) for c, d in cams.items() if d.get("ativa") is False}
        novas = {}
        for c, d in cams.items():
            if d.get("calibracao"):
                try:
                    novas[normalizar_cam_id(c)] = calib_de_armazenada(c, d["calibracao"])
                except Exception:
                    log.exception("Calibração armazenada inválida para %s", c)
        mudou_calib = {k: v.H_img2piso.tolist() for k, v in novas.items()} != \
                      {k: v.H_img2piso.tolist() for k, v in self.calibs_armazenadas.items()}
        self.calibs_armazenadas = novas
        nova_versao = config_versao(remoto)
        if nova_versao != self.versao:
            self.versao, self.cache = nova_versao, {}
        return mudou_calib

    def _ao_mudar_config(self, remoto: dict):
        with self.lock:
            dist_antes = self.parametros["fusao_dist_m"]
            mudou_calib = self._aplicar_config(remoto)
            if self.resolucoes and (mudou_calib or dist_antes != self.parametros["fusao_dist_m"]
                                    or (self.proc and self.zonas != self._zonas_efetivas(self.limites))):
                self._montar_processador(persistir=mudou_calib)

    def calibracoes(self) -> dict[str, CameraCalib]:
        return {**self.calibs_config, **self.calibs_armazenadas}

    def _zonas_efetivas(self, limites) -> dict:
        if self.zonas_config:
            return self.zonas_config
        return zonas_em_grade(limites) if limites else {}

    def _cfg_processador(self) -> dict:
        cfg = copy.deepcopy(self.cfg)
        cfg["cameras"] = [{"cam_id": c} for c in self.resolucoes]
        cfg["zonas"] = self.zonas_config or "auto"
        cfg["fusao"] = {"dist_m": self.parametros["fusao_dist_m"]}
        return cfg

    def _montar_processador(self, persistir=True):
        """(Re)cria o Processador para a sessão atual a partir da última cena."""
        if not set(self.calibracoes()) & set(self.resolucoes):
            self.proc = None                   # detecções esperam na fila até chegar uma calibração
            log.warning("Loja %s: nenhuma câmera da cena tem calibração; envie pelo site", self.loja)
            if persistir:
                self.repo.salvar_config(self.loja, {"cameras": {c: {"resolucao": list(wh)}
                                                                for c, wh in self.resolucoes.items()}})
            return
        self.proc = Processador(self._cfg_processador(), self.calibracoes(), sem_detector=True)
        r = self.proc.preparar_cena(self.resolucoes, self.frames_cena or None)
        self.limites, self.zonas = r["limites"], r["zonas"]
        if self.proc.cameras_sem_calibracao:
            log.warning("Loja %s: câmeras sem calibração (ignoradas): %s", self.loja, self.proc.cameras_sem_calibracao)
        if persistir:
            dados = {"limites": list(map(float, self.limites)),
                     "cameras": {c: {"resolucao": list(wh)} for c, wh in self.resolucoes.items()}}
            if r["planta"] is not None:
                b64 = _jpg_b64(r["planta"])
                if b64:
                    dados["planta_jpg_b64"] = b64
            self.repo.salvar_config(self.loja, dados)

    def aplicar_calibracao(self, cam_id: str, calib: CameraCalib) -> bool:
        """Salva e aplica na hora (sem esperar a notificação do repositório). True se havia cena."""
        cam_id = normalizar_cam_id(cam_id)
        with self.lock:
            d = dict(calib_para_dict(calib), enviado_ts=self.relogio())
            self.calibs_armazenadas[cam_id] = calib_de_armazenada(cam_id, d)
            self.repo.salvar_config(self.loja, {"cameras": {cam_id: {"calibracao": d}}})
            if self.resolucoes:
                self._montar_processador()
                return True
            return False

    # ---------------------------------------------------------------- sessão e cena
    def _nova_sessao(self, sessao: int):
        self._gravar_buffer()
        log.info("Loja %s: nova sessão %s", self.loja, sessao)
        self.sessao, self.ultimo_ts, self.proc = sessao, None, None
        self.resolucoes, self.frames_cena = {}, {}
        self.ao_vivo = {"ts": None, "sessao": sessao, "pessoas": []}
        self.trilhas = {}
        pendentes = [p for p in self.fila_pre_cena if p[0] == sessao]
        self.fila_pre_cena.clear()
        self.fila_pre_cena.extend(pendentes)

    def receber_cena(self, payload: dict):
        sessao, resol, frames, canais = ler_cena_loja(payload)
        with self.lock:
            if self.sessao is not None and sessao < self.sessao:
                return
            if sessao != self.sessao:
                self._nova_sessao(sessao)
            self.resolucoes, self.frames_cena, self.canais = resol, frames, canais
            self._montar_processador()
            pendentes = sorted((p for p in self.fila_pre_cena if p[0] == sessao), key=lambda p: p[1])
            self.fila_pre_cena.clear()
            for p in pendentes:
                self._processar(*p)

    # ---------------------------------------------------------------- detecções
    def receber_deteccoes(self, payload: dict):
        sessao, ts, cams, det = ler_deteccoes(payload)
        with self.lock:
            if self.sessao is not None and sessao < self.sessao:
                return
            if self.sessao is None or sessao > self.sessao or self.proc is None:
                self.fila_pre_cena.append((sessao, ts, cams, det))   # espera a cena da sessão
                return
            self._processar(sessao, ts, cams, det)

    def _processar(self, sessao, ts, cams, det: pd.DataFrame):
        if self.ultimo_ts is not None and ts <= self.ultimo_ts:
            return                                           # duplicata (QoS 1) ou fora de ordem
        if self.cameras_inativas:
            det = det[~det.cam_id.isin(self.cameras_inativas)]
            cams = [c for c in cams if c not in self.cameras_inativas]
        r = self.proc.processar_deteccoes(ts, det, cams)
        self.ultimo_ts = ts
        pessoas = [{"id": int(p.track_id), "x": round(float(p.x_m), 3), "y": round(float(p.y_m), 3),
                    "n_cameras": int(p.n_cameras)} for p in r.pessoas.itertuples()]
        self.ao_vivo = {"ts": ts, "sessao": sessao, "pessoas": pessoas}
        janela = float(self.b["trilha_ao_vivo_s"])
        for p in pessoas:
            self.trilhas.setdefault(p["id"], deque()).append((ts, p["x"], p["y"]))
        for tid in list(self.trilhas):
            tr = self.trilhas[tid]
            while tr and tr[0][0] < ts - janela:
                tr.popleft()
            if not tr:
                del self.trilhas[tid]
        self._acumular(sessao, ts, pessoas, len(det))

    # ---------------------------------------------------------------- histórico por minuto
    def _acumular(self, sessao, ts, pessoas, n_det):
        minuto = int(ts // 60)
        if self.buffer and (self.buffer["minuto"] != minuto or self.buffer["sessao"] != sessao):
            self._gravar_buffer()
        if self.buffer is None:
            self.buffer = {"minuto": minuto, "sessao": sessao, "pontos": [], "instantes": []}
        for p in pessoas:
            self.buffer["pontos"] += [round(ts, 3), p["id"], p["x"], p["y"]]
        self.buffer["instantes"] += [round(ts, 3), len(pessoas), int(n_det)]

    def _doc_buffer(self) -> list[dict]:
        """Documento(s) do minuto corrente (data-model.md, Minuto de dados); divide se passar do limite."""
        b = self.buffer
        if not b:
            return []
        base_id = time.strftime("%Y%m%d%H%M", time.gmtime(b["minuto"] * 60)) + f"_{b['sessao']}"
        doc = {"id": base_id, "inicio_ts": float(b["minuto"] * 60), "sessao": b["sessao"],
               "pontos": list(b["pontos"]), "instantes": list(b["instantes"])}
        if len(json.dumps(doc)) <= MINUTO_MAX_BYTES:
            return [doc]
        partes, n = [], max(2, len(json.dumps(doc)) // MINUTO_MAX_BYTES + 1)
        np_, ni = len(b["pontos"]) // 4, len(b["instantes"]) // 3
        for k in range(n):
            pa, pb = (np_ * k // n) * 4, (np_ * (k + 1) // n) * 4
            ia, ib = (ni * k // n) * 3, (ni * (k + 1) // n) * 3
            partes.append({**doc, "id": f"{base_id}_{k}", "pontos": b["pontos"][pa:pb],
                           "instantes": b["instantes"][ia:ib]})
        return partes

    def _gravar_buffer(self):
        docs = self._doc_buffer()
        self.buffer = None
        for d in docs:
            try:
                self.repo.salvar_minuto(self.loja, d)
            except Exception:
                log.exception("Falha ao gravar o minuto %s da loja %s (dados perdidos)", d["id"], self.loja)

    def documentos_periodo(self, de: float, ate: float) -> list[dict]:
        with self.lock:
            atual = self._doc_buffer()
        docs = self.repo.minutos(self.loja, de, ate)
        ids = {d["id"] for d in docs}
        return docs + [d for d in atual if d["id"] not in ids]

    def tick(self):
        """Chamado periodicamente: grava o minuto encerrado mesmo sem novas detecções; persiste o status."""
        with self.lock:
            if self.buffer and self.relogio() >= (self.buffer["minuto"] + 1) * 60 + 5:
                self._gravar_buffer()
            self._persistir_status()

    # ---------------------------------------------------------------- status da loja
    def receber_status(self, payload: dict):
        p = _checar_versao(payload)
        agora = self.relogio()
        with self.lock:
            self.status_ultimo = p
            self.ultimo_contato_ts = agora
            if self.conexao == "offline":
                self.conexao = "online"
            rec = p.get("recursos") or {}
            self.historico.append({"ts": agora, "fps": p.get("fps"), "lat_ms_p95": p.get("lat_ms_p95"),
                                   "gpu_pct": rec.get("gpu_pct"), "cpu_pct": rec.get("cpu_pct"),
                                   "ram_pct": rec.get("ram_pct")})
            self._persistir_status()

    def receber_conexao(self, texto: str):
        with self.lock:
            self.conexao = texto.strip().lower()
            if self.conexao == "online":
                self.ultimo_contato_ts = self.relogio()
            else:
                self._persistir_status(forcar=True)

    def online(self) -> bool:
        if self.conexao == "offline" or self.ultimo_contato_ts is None:
            return False
        return self.relogio() - self.ultimo_contato_ts <= float(self.b["offline_apos_s"])

    def resumo_status(self) -> dict:
        s = self.status_ultimo or {}
        return {"ts": self.ultimo_contato_ts, "online": self.online(), "estado": s.get("estado"),
                "erro": s.get("erro"), "fps": s.get("fps"), "lat_ms_p95": s.get("lat_ms_p95"),
                "sessao": s.get("sessao"), "modelo": s.get("modelo"), "versao": s.get("versao")}

    def _persistir_status(self, forcar=False):
        agora = self.relogio()
        if self.status_ultimo is None or self.status_ultimo.get("provisorio"):
            return
        if forcar or agora - self._ultimo_persist_status >= float(self.b["status_persistir_cada_s"]):
            self._ultimo_persist_status = agora
            try:
                self.repo.salvar_status(self.loja, self.resumo_status())
            except Exception:
                log.exception("Falha ao gravar o status da loja %s", self.loja)

    def status_api(self) -> dict:
        with self.lock:
            contato = None if self.ultimo_contato_ts is None else round(self.relogio() - self.ultimo_contato_ts, 1)
            atual = None if self.status_ultimo is None else dict(self.status_ultimo)
            return {"online": self.online(), "conexao": self.conexao, "ultimo_contato_s": contato,
                    "atual": atual, "historico": list(self.historico)}

    def ao_vivo_api(self) -> dict:
        with self.lock:
            ids = {p["id"] for p in self.ao_vivo["pessoas"]}
            trilhas = {str(t): [[round(a, 3), b, c] for a, b, c in tr] for t, tr in self.trilhas.items() if t in ids}
            return {**copy.deepcopy(self.ao_vivo), "trilhas": trilhas,
                    "limites": list(self.limites) if self.limites else None}

    # ---------------------------------------------------------------- configuração pelo site
    def config_api(self) -> dict:
        with self.lock:
            remoto = self.repo.config(self.loja)
            cams_remoto = {normalizar_cam_id(c): d for c, d in (remoto.get("cameras") or {}).items()}
            calibs = self.calibracoes()
            nomes = sorted(set(cams_remoto) | set(self.resolucoes) | set(calibs))
            cameras = []
            for c in nomes:
                d = cams_remoto.get(c, {})
                cal = d.get("calibracao") or {}
                cameras.append({
                    "cam_id": c, "ativa": c not in self.cameras_inativas,
                    "calibrada": c in calibs,
                    "origem_calibracao": "upload" if c in self.calibs_armazenadas else ("config" if c in calibs else None),
                    "formato_calibracao": cal.get("origem"), "calibracao_ts": cal.get("enviado_ts"),
                    "resolucao": list(self.resolucoes[c]) if c in self.resolucoes else d.get("resolucao"),
                    "canal": (self.canais or {}).get(c), "na_cena": c in self.resolucoes})
            return {"loja": self.loja, "versao": self.versao,
                    "limites": list(self.limites) if self.limites else remoto.get("limites"),
                    "zonas": self._zonas_efetivas(self.limites), "zonas_personalizadas": bool(remoto.get("zonas")),
                    "parametros": dict(self.parametros),
                    "faixas": {n: {"min": lo, "max": hi} for n, (_, _, lo, hi) in PARAMETROS.items()},
                    "cameras": cameras, "simulacao": remoto.get("simulacao") or {"ligada": True}}

    def atualizar_config(self, zonas=..., parametros: dict | None = None, cameras: dict | None = None) -> dict:
        """Valida e grava; o observador do repositório aplica. ``zonas=None`` volta ao padrão."""
        dados: dict = {}
        if zonas is not ...:
            dados["zonas"] = validar_zonas(zonas) or {}          # ValueError → 422
        if parametros:
            erros = []
            for nome, v in parametros.items():
                if nome not in PARAMETROS:
                    erros.append(f"parâmetro desconhecido: {nome}")
                    continue
                _, _, lo, hi = PARAMETROS[nome]
                try:
                    ok = lo <= float(v) <= hi
                except (TypeError, ValueError):
                    ok = False
                if not ok:
                    erros.append(f"{nome} precisa estar entre {lo} e {hi}")
            if erros:
                raise ValueError("; ".join(erros))
            dados["parametros"] = {**self.repo.config(self.loja).get("parametros", {}),
                                   **{k: float(v) for k, v in parametros.items()}}
        if cameras:
            dados["cameras"] = {normalizar_cam_id(c): {"ativa": bool(d.get("ativa", True))}
                                for c, d in cameras.items()}
        if dados:
            self.repo.salvar_config(self.loja, dados)
            with self.lock:                   # aplica já (o Firestore notifica depois, sem efeito)
                self._ao_mudar_config(self.repo.config(self.loja))
        return self.config_api()

    def imagens_api(self) -> dict:
        with self.lock:
            cams = {c: _jpg_b64(f, 400_000) for c, f in (self.frames_cena or {}).items()}
            return {"planta_jpg_b64": self.repo.config(self.loja).get("planta_jpg_b64"),
                    "limites": list(self.limites) if self.limites else None, "cameras": cams}

    def fechar(self):
        with self.lock:
            self._gravar_buffer()
            self._persistir_status(forcar=True)


class RegistroLojas:
    """Um ``EstadoLoja`` por loja; a loja configurada no YAML existe desde o início."""

    def __init__(self, cfg: dict, repo: Repositorio, relogio=time.time):
        self.cfg, self.repo, self.relogio = cfg, repo, relogio
        self._lojas: dict[str, EstadoLoja] = {}
        self._lock = threading.Lock()
        self.obter(cfg["loja"], criar=True)

    def obter(self, loja: str, criar=False) -> EstadoLoja | None:
        with self._lock:
            if loja not in self._lojas and criar:
                calibs = None if loja == self.cfg["loja"] else {}
                self._lojas[loja] = EstadoLoja(loja, self.cfg, self.repo, self.relogio, calibs)
            return self._lojas.get(loja)

    def todas(self) -> list[EstadoLoja]:
        with self._lock:
            return list(self._lojas.values())

    def tick(self):
        for e in self.todas():
            try:
                e.tick()
            except Exception:
                log.exception("Erro no tick da loja %s", e.loja)

    def fechar(self):
        for e in self.todas():
            e.fechar()
