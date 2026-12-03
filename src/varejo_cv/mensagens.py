"""Formato das mensagens loja → nuvem.

Contrato v1 (legado, ``varejo-processador``): a loja já envia pessoas na planta.

Tópicos MQTT: ``{topico_base}/{loja}/{tipo}``, com ``tipo`` em:
- ``instante``: pessoas na planta naquele momento (1 mensagem por instante processado);
- ``status``: saúde do processador (fps, latência, câmeras conectadas), a cada N segundos;
- ``cena``: limites, zonas e a planta reconstruída (mensagem retida; enviada ao iniciar).
"""
from __future__ import annotations

import base64

import cv2
import numpy as np
import pandas as pd

VERSAO = 1


def topico(base: str, loja: str, tipo: str) -> str:
    return f"{base}/{loja}/{tipo}"


def msg_instante(loja: str, sessao: int, ts: float, pessoas: pd.DataFrame, n_det: int,
                 cameras: list[str], lat_ms: float) -> dict:
    """``p`` = lista compacta ``[track_id, x_m, y_m, n_cameras]`` (cm de precisão)."""
    p = [[int(r.track_id), round(float(r.x_m), 2), round(float(r.y_m), 2), int(r.n_cameras)]
         for r in pessoas.itertuples()] if len(pessoas) else []
    return {"v": VERSAO, "tipo": "instante", "loja": loja, "sessao": sessao, "ts": round(ts, 3),
            "p": p, "n_det": int(n_det), "cams": cameras, "lat_ms": round(lat_ms, 1)}


def msg_status(loja: str, sessao: int, ts: float, latencias_ms: list[float], instantes: int,
               cameras: dict, detector: str, pendentes: int | None = None) -> dict:
    lat = np.asarray(latencias_ms or [np.nan])
    return {"v": VERSAO, "tipo": "status", "loja": loja, "sessao": sessao, "ts": round(ts, 3),
            "instantes": instantes, "lat_ms_media": float(np.nanmean(lat)),
            "lat_ms_p95": float(np.nanpercentile(lat, 95)), "cameras": cameras,
            "detector": detector, "buffer_pendentes": pendentes}


def msg_cena(loja: str, ts: float, limites, zonas: dict, planta_bgr: np.ndarray | None,
             cameras: list[dict]) -> dict:
    planta = None
    if planta_bgr is not None:
        ok, png = cv2.imencode(".jpg", planta_bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
        planta = base64.b64encode(png.tobytes()).decode("ascii") if ok else None
    return {"v": VERSAO, "tipo": "cena", "loja": loja, "ts": round(ts, 3), "limites": list(map(float, limites)),
            "zonas": zonas, "planta_jpg_b64": planta, "cameras": cameras}


def decodificar_planta(b64: str | None) -> np.ndarray | None:
    """Planta em RGB (linha 0 = y mínimo)."""
    if not b64:
        return None
    img = cv2.imdecode(np.frombuffer(base64.b64decode(b64), np.uint8), cv2.IMREAD_COLOR)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


# =========================================================================================
# Contrato v2: a loja só detecta; o backend projeta, funde e rastreia.
# Tópicos ``varejo/{loja}/{deteccoes|cena|status|conexao|comando}``.
# Formato em specs/001-backend-ingestao-loja/contracts/mqtt.md
# =========================================================================================
VERSAO_LOJA = 2
COLUNAS_DET_MIN = ["cam_id", "pe_x", "pe_y", "conf", "pe_cortado"]


def _checar_versao(payload: dict) -> dict:
    if not isinstance(payload, dict) or payload.get("v") != VERSAO_LOJA:
        raise ValueError(f"Versão de mensagem não suportada: {payload.get('v') if isinstance(payload, dict) else payload!r}")
    return payload


def msg_deteccoes(sessao: int, ts: float, cams: list[str], det: pd.DataFrame, lat_ms: float) -> dict:
    """Um instante: pés de todas as câmeras, em pixels da resolução real do frame."""
    d = [[str(r.cam_id), round(float(r.pe_x), 1), round(float(r.pe_y), 1), round(float(r.conf), 3),
          int(bool(r.pe_cortado))] for r in det.itertuples()] if len(det) else []
    return {"v": VERSAO_LOJA, "sessao": int(sessao), "ts": round(float(ts), 3), "cams": list(cams), "d": d,
            "lat_ms": round(float(lat_ms), 1)}


def ler_deteccoes(payload: dict) -> tuple[int, float, list[str], pd.DataFrame]:
    p = _checar_versao(payload)
    det = pd.DataFrame(p.get("d") or [], columns=COLUNAS_DET_MIN)
    det = det.astype({"cam_id": str, "pe_x": float, "pe_y": float, "conf": float})
    det["pe_cortado"] = det["pe_cortado"].astype(bool)
    return int(p["sessao"]), float(p["ts"]), list(p.get("cams") or []), det


def _jpg_reduzido(frame_bgr: np.ndarray, lado_max=640, qualidade=70) -> str | None:
    h, w = frame_bgr.shape[:2]
    escala = min(1.0, lado_max / max(h, w))
    if escala < 1.0:
        frame_bgr = cv2.resize(frame_bgr, (int(round(w * escala)), int(round(h * escala))),
                               interpolation=cv2.INTER_AREA)
    ok, jpg = cv2.imencode(".jpg", frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, int(qualidade)])
    return base64.b64encode(jpg.tobytes()).decode("ascii") if ok else None


def msg_cena_loja(sessao: int, ts: float, cameras: list[dict], frames: dict[str, np.ndarray],
                  lado_max=640, qualidade=70) -> dict:
    """``cameras`` = [{cam_id, canal?}]; ``frames`` = frame BGR em resolução real por câmera."""
    saida = []
    for c in cameras:
        f = frames.get(c["cam_id"])
        if f is None:
            continue
        saida.append({"cam_id": c["cam_id"], "w": int(f.shape[1]), "h": int(f.shape[0]),
                      "canal": c.get("canal"), "jpg_b64": _jpg_reduzido(f, lado_max, qualidade)})
    return {"v": VERSAO_LOJA, "sessao": int(sessao), "ts": round(float(ts), 3), "cameras": saida}


def ler_cena_loja(payload: dict) -> tuple[int, dict[str, tuple[int, int]], dict[str, np.ndarray], dict]:
    """Retorna (sessao, resoluções reais (w, h), frames BGR reduzidos, canais)."""
    p = _checar_versao(payload)
    resol, frames, canais = {}, {}, {}
    for c in p.get("cameras", []):
        resol[c["cam_id"]] = (int(c["w"]), int(c["h"]))
        canais[c["cam_id"]] = c.get("canal")
        if c.get("jpg_b64"):
            img = cv2.imdecode(np.frombuffer(base64.b64decode(c["jpg_b64"]), np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                frames[c["cam_id"]] = img
    return int(p["sessao"]), resol, frames, canais


CAMPOS_STATUS = ["sessao", "ts", "estado", "erro", "uptime_s", "versao", "modelo", "dispositivo", "fps",
                 "lat_ms_media", "lat_ms_p95", "instantes", "cameras", "pendentes", "recursos"]
ESTADOS_LOJA = ("preparando", "processando", "pausada", "erro")


def msg_status_loja(**campos) -> dict:
    desconhecidos = set(campos) - set(CAMPOS_STATUS)
    if desconhecidos:
        raise ValueError(f"Campos de status desconhecidos: {sorted(desconhecidos)}")
    if campos.get("estado") not in ESTADOS_LOJA:
        raise ValueError(f"Estado inválido: {campos.get('estado')!r}")
    return {"v": VERSAO_LOJA, **{k: campos.get(k) for k in CAMPOS_STATUS}}


def msg_comando(ligada: bool, ts: float) -> dict:
    return {"v": VERSAO_LOJA, "ligada": bool(ligada), "ts": round(float(ts), 3)}


def ler_comando(payload: dict) -> bool:
    return bool(_checar_versao(payload)["ligada"])
