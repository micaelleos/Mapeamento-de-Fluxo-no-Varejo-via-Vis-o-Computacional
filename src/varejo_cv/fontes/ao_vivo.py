"""Fonte ao vivo (RTSP): uma thread por canal guarda só o frame mais recente.

Padrão "último frame": se o processamento for mais lento que o stream, frames antigos são
descartados em vez de acumular atraso. A sincronização entre câmeras é pelo horário de captura,
porque câmeras reais não compartilham número de frame.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import threading
import time

# silencia avisos do decodificador H.264 ao entrar no meio do stream (ex.: "co located POCs")
os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "-8")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from .base import Fonte, FramePacket, Instante

log = logging.getLogger(__name__)


def tamanho_do_stream(url: str, timeout=15) -> tuple[int, int]:
    """Largura e altura do stream via ffprobe."""
    cmd = ["ffprobe", "-v", "error", "-rtsp_transport", "tcp", "-select_streams", "v:0",
           "-show_entries", "stream=width,height", "-of", "json", url]
    if not url.startswith("rtsp"):
        cmd.remove("-rtsp_transport"); cmd.remove("tcp")
    saida = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=True).stdout
    s = json.loads(saida)["streams"][0]
    return int(s["width"]), int(s["height"])


class _LeitorOpenCV:
    """Decodificação pela CPU (FFmpeg embutido no OpenCV). Simples e suficiente para substreams."""

    def __init__(self, url):
        self.cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    def ler(self):
        ok, frame = self.cap.read()
        return frame if ok else None

    def fechar(self):
        self.cap.release()


class _LeitorFFmpeg:
    """FFmpeg como subprocesso; com ``cuda=True`` decodifica no NVDEC da placa NVIDIA."""

    def __init__(self, url, cuda=False, fps_saida=None):
        self.largura, self.altura = tamanho_do_stream(url)
        cmd = ["ffmpeg", "-loglevel", "error", "-nostdin"]
        if url.startswith("rtsp"):
            cmd += ["-rtsp_transport", "tcp"]
        if cuda:
            cmd += ["-hwaccel", "cuda"]
        cmd += ["-i", url]
        if fps_saida:
            cmd += ["-vf", f"fps={fps_saida}"]
        cmd += ["-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     bufsize=self.largura * self.altura * 3)

    def ler(self):
        n = self.largura * self.altura * 3
        buf = self.proc.stdout.read(n)
        if not buf or len(buf) < n:
            return None
        return np.frombuffer(buf, np.uint8).reshape(self.altura, self.largura, 3)

    def fechar(self):
        self.proc.kill()
        self.proc.wait(timeout=5)


class LeitorRTSP(threading.Thread):
    """Lê um canal continuamente, guarda o último frame e reconecta sozinho se cair."""

    def __init__(self, cam_id: str, url: str, decodificador="opencv", fps_decodificacao=None,
                 espera_reconexao_s=2.0):
        super().__init__(daemon=True, name=f"rtsp-{cam_id}")
        self.cam_id, self.url, self.decodificador = cam_id, url, decodificador
        self.fps_decodificacao = fps_decodificacao
        self.espera = espera_reconexao_s
        self._ultimo: tuple[float, np.ndarray] | None = None
        self._lock = threading.Lock()
        self._parar = threading.Event()
        self.conectado = False
        self.reconexoes = 0
        self.frames_lidos = 0

    def _abrir(self):
        if self.decodificador == "opencv":
            return _LeitorOpenCV(self.url)
        if self.decodificador in ("ffmpeg", "ffmpeg_cuda"):
            if not shutil.which("ffmpeg"):
                raise RuntimeError("ffmpeg não encontrado no PATH")
            return _LeitorFFmpeg(self.url, cuda=self.decodificador == "ffmpeg_cuda",
                                 fps_saida=self.fps_decodificacao)
        raise ValueError(f"Decodificador desconhecido: {self.decodificador}")

    def run(self):
        while not self._parar.is_set():
            leitor = None
            try:
                leitor = self._abrir()
                while not self._parar.is_set():
                    frame = leitor.ler()
                    if frame is None:
                        break
                    with self._lock:
                        self._ultimo = (time.time(), frame)
                    self.conectado = True
                    self.frames_lidos += 1
            except Exception as e:  # câmera fora do ar, URL errada, timeout...
                log.warning("[%s] erro de leitura: %s", self.cam_id, e)
            finally:
                if leitor is not None:
                    leitor.fechar()
            self.conectado = False
            if not self._parar.is_set():
                self.reconexoes += 1
                self._parar.wait(self.espera)

    def ultimo_frame(self) -> tuple[float, np.ndarray] | None:
        with self._lock:
            return self._ultimo

    def parar(self):
        self._parar.set()


class FonteAoVivo(Fonte):
    """
    A cada ``1/fps_amostragem`` segundos, pega o último frame de cada canal. Canais cujo frame é
    mais velho que ``idade_max_frame_s`` (câmera travada/desconectada) ficam de fora do instante.
    """

    def __init__(self, urls: dict[str, str], fps_amostragem=2.0, decodificador="opencv",
                 idade_max_frame_s=1.0, tolerancia_sinc_s=0.25, espera_inicial_s=10.0):
        self.urls = urls
        self.intervalo = 1.0 / fps_amostragem
        self.idade_max = idade_max_frame_s
        self.tolerancia = tolerancia_sinc_s
        self.espera_inicial = espera_inicial_s
        fps_dec = None if decodificador == "opencv" else max(5.0, fps_amostragem * 2)
        self.leitores = {c: LeitorRTSP(c, u, decodificador, fps_dec) for c, u in urls.items()}
        self._parar = threading.Event()

    def __iter__(self):
        for leitor in self.leitores.values():
            leitor.start()
        limite = time.time() + self.espera_inicial
        while time.time() < limite and not all(l.ultimo_frame() for l in self.leitores.values()):
            time.sleep(0.1)
        proximo = time.time()
        while not self._parar.is_set():
            agora = time.time()
            pacotes = []
            for cam_id, leitor in self.leitores.items():
                ultimo = leitor.ultimo_frame()
                if ultimo and agora - ultimo[0] <= self.idade_max:
                    pacotes.append(FramePacket(cam_id, ultimo[0], ultimo[1]))
            if pacotes:
                # sincronização por horário: descarta frames muito distantes do mais recente
                ref = max(p.ts for p in pacotes)
                pacotes = [p for p in pacotes if ref - p.ts <= self.tolerancia]
                yield Instante(ref, pacotes)
            proximo += self.intervalo
            self._parar.wait(max(0.0, proximo - time.time()))
            if time.time() - proximo > 5 * self.intervalo:  # processamento atrasou muito: realinha
                proximo = time.time()

    def saude(self) -> dict:
        return {c: {"conectado": l.conectado, "reconexoes": l.reconexoes, "frames": l.frames_lidos}
                for c, l in self.leitores.items()}

    def parar(self):
        self._parar.set()
        for leitor in self.leitores.values():
            leitor.parar()
