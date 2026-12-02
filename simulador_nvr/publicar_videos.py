"""Simulador de NVR: publica o vídeo de cada câmera em loop no MediaMTX, nas mesmas URLs que um NVR
de verdade teria. O processador não percebe a diferença.

    python simulador_nvr/publicar_videos.py --config configs/scene_071_nvr.yaml \
        --videos dados/scene_071 --servidor localhost:8554
"""
from __future__ import annotations

import argparse
import logging
import signal
import subprocess
import sys
import time
from pathlib import Path

from varejo_cv.config import carregar_config
from varejo_cv.fontes.nvr import criar_nvr

log = logging.getLogger("simulador_nvr")


def comando_ffmpeg(video: Path, url: str, transcodificar: bool) -> list[str]:
    cmd = ["ffmpeg", "-loglevel", "error", "-nostdin", "-re", "-stream_loop", "-1", "-i", str(video), "-an"]
    if transcodificar:  # para vídeos que não são H.264 (ou para simular o substream em 720p)
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-g", "30"]
    else:
        cmd += ["-c", "copy"]
    return cmd + ["-f", "rtsp", "-rtsp_transport", "tcp", url]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="config do processador (usa nvr.marca e os canais)")
    ap.add_argument("--videos", required=True, help="pasta com <cam_id>/video.mp4")
    ap.add_argument("--servidor", default="localhost:8554", help="host:porta do MediaMTX")
    ap.add_argument("--transcodificar", action="store_true", help="recomprime em H.264 em vez de copiar")
    a = ap.parse_args(argv)
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    cfg = carregar_config(a.config)
    host, porta = a.servidor.rsplit(":", 1)
    cfg_nvr = dict(cfg["fonte"]["nvr"], host=host, porta_rtsp=int(porta), usuario="", senha="")
    if cfg_nvr["marca"] in ("intelbras", "dahua"):
        sys.exit("O MediaMTX não diferencia canais por parâmetros de URL (?channel=N). "
                 "Use marca 'hikvision' ou 'generico' na simulação.")
    nvr = criar_nvr(cfg_nvr)

    processos = {}
    for cam in cfg["cameras"]:
        video = Path(a.videos) / cam["cam_id"] / "video.mp4"
        if not video.exists():
            sys.exit(f"Vídeo não encontrado: {video}")
        url = nvr.url_ao_vivo(cam["canal"], cam.get("substream", cfg["fonte"]["substream"]))
        processos[cam["cam_id"]] = (comando_ffmpeg(video, url, a.transcodificar), None)
        log.info("canal %s ← %s  (%s)", cam["canal"], video, url)

    rodando = {"sim": True}
    signal.signal(signal.SIGTERM, lambda *_: rodando.update(sim=False))
    signal.signal(signal.SIGINT, lambda *_: rodando.update(sim=False))
    try:
        while rodando["sim"]:
            for cam_id, (cmd, proc) in list(processos.items()):
                if proc is None or proc.poll() is not None:   # (re)inicia canais que caíram
                    if proc is not None:
                        log.warning("canal %s caiu; reiniciando", cam_id)
                    processos[cam_id] = (cmd, subprocess.Popen(cmd))
            time.sleep(1)
    finally:
        for _, proc in processos.values():
            if proc:
                proc.terminate()


if __name__ == "__main__":
    main()
