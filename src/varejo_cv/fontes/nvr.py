"""Adaptadores de NVR: montam as URLs ao vivo e de gravação de cada canal e falam com a API HTTP.

O resto do pipeline não sabe qual fabricante está do outro lado. Para um fabricante novo, basta
uma subclasse de ``NVR``.
"""
from __future__ import annotations

import logging
import subprocess
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

log = logging.getLogger(__name__)


class NVR(ABC):
    marca = "abstrato"

    def __init__(self, host, usuario="", senha="", porta_rtsp=554, porta_http=80, **_):
        self.host, self.usuario, self.senha = host, usuario or "", senha or ""
        self.porta_rtsp, self.porta_http = int(porta_rtsp), int(porta_http)

    @property
    def _cred(self) -> str:
        if not self.usuario:
            return ""
        return f"{quote(self.usuario, safe='')}:{quote(self.senha, safe='')}@"

    @property
    def _base_rtsp(self) -> str:
        return f"rtsp://{self._cred}{self.host}:{self.porta_rtsp}"

    @abstractmethod
    def url_ao_vivo(self, canal: int, substream: bool = True) -> str: ...

    @abstractmethod
    def url_gravacao(self, canal: int, inicio: datetime, fim: datetime, substream: bool = True) -> str: ...

    # --- API HTTP (opcional; usa requests se instalado) ----------------------------------
    def snapshot(self, canal: int):
        raise NotImplementedError(f"snapshot não implementado para {self.marca}")

    def __repr__(self):
        return f"{type(self).__name__}(host={self.host!r})"


class NVRHikvision(NVR):
    """Canal N: /Streaming/Channels/N01 (principal) e N02 (substream). Gravação: /Streaming/tracks/."""
    marca = "hikvision"

    def _trilha(self, canal, substream):
        return f"{int(canal)}{'02' if substream else '01'}"

    def url_ao_vivo(self, canal, substream=True):
        return f"{self._base_rtsp}/Streaming/Channels/{self._trilha(canal, substream)}"

    def url_gravacao(self, canal, inicio, fim, substream=True):
        fmt = lambda d: d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        return (f"{self._base_rtsp}/Streaming/tracks/{self._trilha(canal, substream)}"
                f"?starttime={fmt(inicio)}&endtime={fmt(fim)}")

    def snapshot(self, canal):
        return _snapshot_http(f"http://{self.host}:{self.porta_http}/ISAPI/Streaming/channels/"
                              f"{self._trilha(canal, False)}/picture", self.usuario, self.senha)


class NVRIntelbras(NVR):
    """Intelbras/Dahua: /cam/realmonitor?channel=N&subtype=0|1 e /cam/playback (horário local do NVR)."""
    marca = "intelbras"

    def url_ao_vivo(self, canal, substream=True):
        return f"{self._base_rtsp}/cam/realmonitor?channel={int(canal)}&subtype={1 if substream else 0}"

    def url_gravacao(self, canal, inicio, fim, substream=True):
        fmt = lambda d: d.strftime("%Y_%m_%d_%H_%M_%S")
        return (f"{self._base_rtsp}/cam/playback?channel={int(canal)}&subtype={1 if substream else 0}"
                f"&starttime={fmt(inicio)}&endtime={fmt(fim)}")

    def snapshot(self, canal):
        return _snapshot_http(f"http://{self.host}:{self.porta_http}/cgi-bin/snapshot.cgi?channel={int(canal)}",
                              self.usuario, self.senha)


class NVRGenerico(NVR):
    """URLs por modelo de texto, ex.: ``rtsp://{cred}{host}:{porta}/canal{canal}``. Útil para MediaMTX."""
    marca = "generico"

    def __init__(self, *a, modelo_url="rtsp://{cred}{host}:{porta}/canal{canal}", **k):
        super().__init__(*a, **k)
        self.modelo_url = modelo_url

    def url_ao_vivo(self, canal, substream=True):
        return self.modelo_url.format(cred=self._cred, host=self.host, porta=self.porta_rtsp,
                                      canal=int(canal), sub=int(bool(substream)))

    def url_gravacao(self, canal, inicio, fim, substream=True):
        raise NotImplementedError("NVR genérico não tem URL de gravação")


MARCAS = {"hikvision": NVRHikvision, "intelbras": NVRIntelbras, "dahua": NVRIntelbras,
          "generico": NVRGenerico}


def criar_nvr(cfg_nvr: dict) -> NVR:
    cfg = dict(cfg_nvr)
    marca = cfg.pop("marca", "hikvision").lower()
    if marca not in MARCAS:
        raise ValueError(f"Marca de NVR não suportada: {marca}. Opções: {sorted(MARCAS)}")
    if marca != "generico" or cfg.get("modelo_url") is None:
        cfg.pop("modelo_url", None)
    return MARCAS[marca](**cfg)


def _snapshot_http(url, usuario, senha):
    """Baixa um JPEG por HTTP com autenticação digest (padrão de NVRs) e devolve a imagem BGR."""
    import cv2
    import numpy as np
    import requests
    from requests.auth import HTTPDigestAuth
    r = requests.get(url, auth=HTTPDigestAuth(usuario, senha), timeout=10)
    r.raise_for_status()
    return cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)


def baixar_gravacao(url: str, destino: str | Path, duracao_s: float | None = None, timeout_s=None) -> Path:
    """
    Copia um trecho gravado do NVR para um .mp4 local sem recomprimir (``-c copy``).
    O modo lote processa esses arquivos depois, na velocidade máxima da GPU.
    """
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-nostdin"]
    if url.startswith("rtsp"):
        cmd += ["-rtsp_transport", "tcp"]
    cmd += ["-i", url]
    if duracao_s:
        cmd += ["-t", str(duracao_s)]
    cmd += ["-c", "copy", "-an", str(destino)]
    log.info("Baixando gravação → %s", destino)
    subprocess.run(cmd, check=True, timeout=timeout_s)
    return destino
