"""Gera uma cena sintética no mesmo formato da NVIDIA ``scene_071`` (calibração, GT e vídeos).

Serve para testes automatizados e para demonstrar o sistema sem baixar o dataset. As "pessoas" são
prismas vermelhos de 1,7 m que andam e param entre pontos aleatórios.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np


def _look_at(C, alvo):
    z = alvo - C; z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.stack([x, y, z])
    return np.c_[R, -R @ C]


def gerar_cena(destino, n_pessoas=8, duracao_s=20, fps=30, largura=1920, altura=1080,
               area=(20.0, 12.0), seed=42, h264=True) -> dict:
    """Cria ``destino/{calibration_2025_format.json, ground_truth.txt, camera_XXXX/video.mp4}``."""
    destino = Path(destino); destino.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    W, H = area
    f = 1200 * largura / 1920
    K = np.array([[f, 0, largura / 2], [0, f, altura / 2], [0, 0, 1.0]])
    cams = {644: ([0, 0, 4], [W * .4, H * .5, 0]), 645: ([W, 0, 4], [W * .6, H * .5, 0]),
            646: ([W, H, 4], [W * .6, H * .5, 0]), 647: ([0, H, 4], [W * .4, H * .5, 0])}
    Rts = {c: _look_at(np.array(p, float), np.array(a, float)) for c, (p, a) in cams.items()}
    sensores = [{"type": "camera", "id": f"Camera_{c:04d}", "intrinsicMatrix": K.tolist(),
                 "extrinsicMatrix": Rt.tolist(), "cameraMatrix": (K @ Rt).tolist(),
                 "attributes": [{"name": "fps", "value": str(fps)}, {"name": "frameWidth", "value": str(largura)},
                                {"name": "frameHeight", "value": str(altura)}]}
                for c, Rt in Rts.items()]
    (destino / "calibration_2025_format.json").write_text(json.dumps({"sensors": sensores}))

    T = int(duracao_s * fps)
    traj = np.zeros((n_pessoas, T, 2))
    lo, hi = np.array([2, 2]), np.array([W - 2, H - 2])
    for i in range(n_pessoas):
        pos, k = rng.uniform(lo, hi), 0
        while k < T:
            if rng.random() < 0.35:
                d = int(rng.uniform(4, 8) * fps); traj[i, k:k + d] = pos; k += d
            else:
                alvo = rng.uniform(lo, hi)
                d = max(int(np.linalg.norm(alvo - pos) / 1.2 * fps), 1)
                seg = pos + (alvo - pos) * (np.arange(1, d + 1) / d)[:, None]
                traj[i, k:k + d] = seg[:T - k]; pos, k = alvo, k + d

    linhas, caixas = [], {c: [[] for _ in range(T)] for c in cams}
    for c, Rt in Rts.items():
        P = K @ Rt
        for fr in range(T):
            for i in range(n_pessoas):
                X, Y = traj[i, fr]
                pe, cab = P @ [X, Y, 0, 1], P @ [X, Y, 1.7, 1]
                if pe[2] <= 0:
                    continue
                u, v = pe[:2] / pe[2]
                v2 = cab[1] / cab[2]
                w = 0.4 * (v - v2)
                x1, x2 = u - w / 2, u + w / 2
                if x2 < 0 or x1 > largura or v < 0 or v2 > altura:
                    continue
                b = (max(x1, 0), max(v2, 0), min(x2, largura), min(v, altura))
                linhas.append(f"{c} {i + 1} {fr} {b[0]:.1f} {b[1]:.1f} {b[2] - b[0]:.1f} {b[3] - b[1]:.1f} {X:.3f} {Y:.3f}")
                caixas[c][fr].append(b)
    (destino / "ground_truth.txt").write_text("\n".join(linhas) + "\n")

    A = np.diag([10.0, 10.0, 1.0])
    tex = np.full((int(H * 10) + 1, int(W * 10) + 1, 3), 200, np.uint8)
    tex[::10, :] = 120; tex[:, ::10] = 120
    cv2.rectangle(tex, (40, 30), (80, 50), (60, 140, 60), -1)
    cv2.rectangle(tex, (130, 70), (170, 95), (60, 60, 160), -1)
    usar_ffmpeg = h264 and shutil.which("ffmpeg")
    for c, Rt in Rts.items():
        Hm = (K @ Rt)[:, [0, 1, 3]]
        piso = cv2.warpPerspective(tex, Hm @ np.linalg.inv(A), (largura, altura), borderValue=(90, 90, 90))
        pasta = destino / f"camera_{c:04d}"; pasta.mkdir(exist_ok=True)
        tmp = pasta / ("bruto.mp4" if usar_ffmpeg else "video.mp4")
        vw = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*"mp4v"), fps, (largura, altura))
        for fr in range(T):
            img = piso.copy()
            for x1, y1, x2, y2 in caixas[c][fr]:
                cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (30, 30, 200), -1)
            vw.write(img)
        vw.release()
        if usar_ffmpeg:  # H.264 permite publicar via RTSP sem recomprimir (-c copy)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-c:v", "libx264",
                            "-preset", "veryfast", "-pix_fmt", "yuv420p", "-g", str(fps), str(pasta / "video.mp4")],
                           check=True)
            tmp.unlink()
    return {"cameras": [f"camera_{c:04d}" for c in cams], "n_linhas_gt": len(linhas), "fps": fps}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("destino")
    ap.add_argument("--duracao", type=float, default=60)
    ap.add_argument("--pessoas", type=int, default=8)
    a = ap.parse_args()
    print(gerar_cena(a.destino, a.pessoas, a.duracao))
