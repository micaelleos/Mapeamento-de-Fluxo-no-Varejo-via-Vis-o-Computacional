"""Formato das mensagens loja → nuvem. Só metadados: nenhuma imagem de pessoa sai da loja.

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
