"""Fonte de vídeos gravados: uma thread por câmera, sincronização pelo índice do frame.

Serve para três casos: os vídeos do dataset, as gravações baixadas do NVR (modo lote) e a
simulação "como se fosse ao vivo" (``tempo_real=True``).
"""
from __future__ import annotations

import queue
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import logging

import cv2

from .base import Fonte, FramePacket, Instante

log = logging.getLogger(__name__)


@dataclass
class _Fim:
    cam_id: str
    erro: str | None = None


class CameraArquivo(threading.Thread):
    """Lê um vídeo e publica ``FramePacket`` numa fila, amostrando 1 a cada ``passo`` frames."""

    def __init__(self, cam_id, caminho, fila, frame_ini, frame_fim, passo, ts0, fps,
                 tempo_real=False, repetir=False, parar: threading.Event | None = None):
        super().__init__(daemon=True, name=f"arquivo-{cam_id}")
        self.cam_id, self.caminho, self.fila = cam_id, str(caminho), fila
        self.frame_ini, self.frame_fim, self.passo = frame_ini, frame_fim, passo
        self.ts0, self.fps, self.tempo_real, self.repetir = ts0, fps, tempo_real, repetir
        self.parar = parar or threading.Event()

    def run(self):
        volta, erro = 0, None
        try:
            while not self.parar.is_set():
                n = self._uma_passada(volta)
                if n is None:
                    erro = f"não abriu {self.caminho}"
                    break
                volta += 1
                if not self.repetir or n == 0:
                    break
        except Exception as e:                       # noqa: BLE001 — vira erro da câmera, não da sessão
            erro = f"{type(e).__name__}: {e}"
        finally:
            self.fila.put(_Fim(self.cam_id, erro))

    def _uma_passada(self, volta: int) -> int | None:
        """Lê o vídeo uma vez; ``None`` se o arquivo não abre."""
        cap = cv2.VideoCapture(self.caminho)
        if not cap.isOpened():
            cap.release()
            return None
        n = 0
        try:
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 10**9
            fim = min(self.frame_fim or total, total)
            deslocamento = volta * (fim - self.frame_ini)     # índices contínuos entre voltas
            cap.set(cv2.CAP_PROP_POS_FRAMES, self.frame_ini)
            t_inicio_real = time.time()
            for idx in range(self.frame_ini, fim):
                if self.parar.is_set():
                    break
                if not cap.grab():
                    break
                if (idx - self.frame_ini) % self.passo:
                    continue
                ok, frame = cap.retrieve()
                if not ok:
                    break
                idx_global = idx + deslocamento
                if self.tempo_real:
                    alvo = t_inicio_real + (idx - self.frame_ini) / self.fps
                    time.sleep(max(0.0, alvo - time.time()))
                self.fila.put(FramePacket(self.cam_id, self.ts0 + idx_global / self.fps, frame, idx_global))
                n += 1
        finally:
            cap.release()
        return n


def _fps_do_primeiro_que_abre(caminhos) -> float | None:
    for caminho in caminhos:
        cap = cv2.VideoCapture(str(caminho))
        fps = cap.get(cv2.CAP_PROP_FPS) if cap.isOpened() else 0.0
        cap.release()
        if fps:
            return float(fps)
    return None


class FonteArquivos(Fonte):
    """
    Lê ``{cam_id: caminho_do_video}`` em paralelo e entrega um ``Instante`` por frame amostrado,
    já com todas as câmeras daquele frame.

    Uma câmera cujo vídeo não abre (arquivo corrompido, codec não suportado) é descartada com um
    aviso e fica em ``cameras_com_erro``; as outras seguem. Só levanta erro se nenhuma câmera abrir.
    """

    def __init__(self, videos: dict[str, str | Path], fps_amostragem=2.0, inicio_s=0.0, duracao_s=None,
                 ts0: float | None = None, tempo_real=False, repetir=False, fps_video=None,
                 tamanho_fila=64, timeout_s=60.0):
        self.videos = {c: Path(v) for c, v in videos.items()}
        faltando = [str(v) for v in self.videos.values() if not v.exists()]
        if faltando:
            raise FileNotFoundError(f"Vídeos não encontrados: {faltando[:3]}")
        self.fps = float(fps_video or _fps_do_primeiro_que_abre(self.videos.values()) or 30.0)
        self.passo = max(1, int(round(self.fps / fps_amostragem)))
        self.frame_ini = int(inicio_s * self.fps)
        self.frame_fim = None if duracao_s is None else self.frame_ini + int(duracao_s * self.fps)
        self.ts0 = time.time() if ts0 is None else ts0
        self.tempo_real, self.repetir = tempo_real, repetir
        self.timeout_s = timeout_s
        self._fila: queue.Queue = queue.Queue(maxsize=tamanho_fila)
        self._parar = threading.Event()
        self._threads: list[CameraArquivo] = []
        self.cameras_com_erro: dict[str, str] = {}

    def __iter__(self):
        cameras = list(self.videos)
        self._threads = [CameraArquivo(c, v, self._fila, self.frame_ini, self.frame_fim, self.passo,
                                       self.ts0, self.fps, self.tempo_real, self.repetir, self._parar)
                         for c, v in self.videos.items()]
        for th in self._threads:
            th.start()
        self.cameras_com_erro = {}
        ativas, ultimo = set(cameras), {c: -1 for c in cameras}
        alguma_leu = False
        buffer: dict[int, dict[str, FramePacket]] = defaultdict(dict)
        while ativas:
            try:
                item = self._fila.get(timeout=self.timeout_s)
            except queue.Empty:
                break
            if isinstance(item, _Fim):
                ativas.discard(item.cam_id)
                if item.erro:
                    self.cameras_com_erro[item.cam_id] = item.erro
                    log.warning("[%s] %s — câmera descartada, seguindo com as outras", item.cam_id, item.erro)
                    if not ativas and not alguma_leu:
                        raise RuntimeError("nenhuma câmera abriu: " + "; ".join(
                            f"[{c}] {e}" for c, e in self.cameras_com_erro.items()))
            else:
                alguma_leu = True
                buffer[item.frame_idx][item.cam_id] = item
                ultimo[item.cam_id] = item.frame_idx
            limite = min((ultimo[c] for c in ativas), default=float("inf"))
            for idx in sorted(k for k in buffer if k <= limite):
                pacotes = buffer.pop(idx)
                lista = [pacotes[c] for c in cameras if c in pacotes]
                yield Instante(lista[0].ts, lista)
        for idx in sorted(buffer):
            lista = list(buffer.pop(idx).values())
            yield Instante(lista[0].ts, lista)

    def parar(self):
        self._parar.set()
        # esvazia a fila para destravar threads bloqueadas em put()
        try:
            while True:
                self._fila.get_nowait()
        except queue.Empty:
            pass
