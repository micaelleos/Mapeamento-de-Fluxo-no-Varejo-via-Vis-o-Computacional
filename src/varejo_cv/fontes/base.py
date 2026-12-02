"""Tipos comuns às fontes de vídeo. Todas entregam um iterador de ``Instante``."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class FramePacket:
    """Um frame de uma câmera."""
    cam_id: str
    ts: float                              # horário de captura (epoch, segundos)
    frame: np.ndarray = field(repr=False)
    frame_idx: int = -1                    # índice no vídeo (só fontes de arquivo; -1 em RTSP)


@dataclass
class Instante:
    """Frames de várias câmeras que representam o mesmo momento da loja."""
    ts: float
    pacotes: list[FramePacket]

    @property
    def frame_idx(self) -> int:
        return self.pacotes[0].frame_idx if self.pacotes else -1


class Fonte:
    """Interface: ``for instante in fonte: ...`` e ``fonte.parar()``."""

    def __iter__(self):
        raise NotImplementedError

    def parar(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.parar()
