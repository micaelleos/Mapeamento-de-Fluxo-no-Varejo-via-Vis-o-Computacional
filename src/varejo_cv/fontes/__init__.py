"""Fontes de vídeo: arquivos, RTSP ao vivo e NVR (ao vivo ou gravação)."""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from .ao_vivo import FonteAoVivo, LeitorRTSP
from .arquivos import FonteArquivos
from .base import Fonte, FramePacket, Instante
from .nvr import NVR, NVRGenerico, NVRHikvision, NVRIntelbras, baixar_gravacao, criar_nvr

log = logging.getLogger(__name__)

__all__ = ["Fonte", "FramePacket", "Instante", "FonteArquivos", "FonteAoVivo", "LeitorRTSP",
           "NVR", "NVRHikvision", "NVRIntelbras", "NVRGenerico", "criar_nvr", "baixar_gravacao",
           "criar_fonte"]


def _iso_para_epoch(valor) -> float | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    return datetime.fromisoformat(str(valor)).timestamp()


def criar_fonte(cfg: dict) -> Fonte:
    """Monta a fonte descrita em ``cfg['fonte']`` para as câmeras de ``cfg['cameras']``."""
    f = cfg["fonte"]
    cameras = cfg["cameras"]
    tipo = f["tipo"]

    if tipo == "arquivos":
        base = Path(f["diretorio"])
        videos = {c["cam_id"]: Path(c["video"]) if c.get("video") else base / c["cam_id"] / "video.mp4"
                  for c in cameras}
        return FonteArquivos(videos, f["fps_amostragem"], f["inicio_s"], f["duracao_s"],
                             ts0=_iso_para_epoch(f["relogio_inicio"]), tempo_real=f["tempo_real"],
                             repetir=f["repetir"])

    nvr = criar_nvr(f["nvr"])
    if tipo == "nvr_ao_vivo":
        urls = {c["cam_id"]: nvr.url_ao_vivo(c["canal"], c.get("substream", f["substream"])) for c in cameras}
        return FonteAoVivo(urls, f["fps_amostragem"], f["decodificador"], f["idade_max_frame_s"],
                           f["tolerancia_sinc_s"])

    if tipo == "nvr_gravacao":
        g = f["gravacao"]
        inicio, fim = datetime.fromisoformat(g["inicio"]), datetime.fromisoformat(g["fim"])
        destino = Path(g["diretorio_temp"]) / cfg["loja"] / inicio.strftime("%Y%m%d_%H%M%S")
        videos = {}
        for c in cameras:
            url = nvr.url_gravacao(c["canal"], inicio, fim, c.get("substream", f["substream"]))
            videos[c["cam_id"]] = baixar_gravacao(url, destino / f"{c['cam_id']}.mp4",
                                                  duracao_s=(fim - inicio).total_seconds())
        return FonteArquivos(videos, f["fps_amostragem"], ts0=inicio.timestamp())

    raise ValueError(f"Tipo de fonte desconhecido: {tipo}")
