"""Detectores de pessoas. Todos devolvem um DataFrame com as colunas ``COLUNAS_DET``.

- ``DetectorYOLO``: Ultralytics (``.pt``, ou ``.engine`` do TensorRT na GPU da loja).
- ``DetectorGT``: usa o gabarito do dataset com ruído e falhas aleatórias. Permite rodar e
  demonstrar todo o sistema sem GPU. Só funciona com fontes de arquivo (precisa do índice do frame).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .fontes.base import FramePacket

COLUNAS_DET = ["cam_id", "frame_idx", "ts", "x1", "y1", "x2", "y2", "conf", "pe_x", "pe_y", "pe_cortado"]


def _linha(p: FramePacket, x1, y1, x2, y2, conf, margem_borda_px=3):
    return (p.cam_id, p.frame_idx, p.ts, float(x1), float(y1), float(x2), float(y2), float(conf),
            (x1 + x2) / 2.0, float(y2), bool(y2 >= p.frame.shape[0] - margem_borda_px))


class DetectorYOLO:
    def __init__(self, modelo="yolo11n.pt", conf=0.35, iou=0.5, imgsz=960, device=None, **_):
        from ultralytics import YOLO
        self.modelo = YOLO(modelo, task="detect")
        self.conf, self.iou, self.imgsz, self.device = conf, iou, imgsz, device
        self.nome = str(modelo)

    def __call__(self, pacotes: list[FramePacket]) -> pd.DataFrame:
        if not pacotes:
            return pd.DataFrame(columns=COLUNAS_DET)
        resultados = self.modelo.predict([p.frame for p in pacotes], classes=[0], conf=self.conf,
                                         iou=self.iou, imgsz=self.imgsz, device=self.device, verbose=False)
        linhas = []
        for p, res in zip(pacotes, resultados):
            for (x1, y1, x2, y2), c in zip(res.boxes.xyxy.cpu().numpy(), res.boxes.conf.cpu().numpy()):
                linhas.append(_linha(p, x1, y1, x2, y2, c))
        return pd.DataFrame(linhas, columns=COLUNAS_DET)


class DetectorGT:
    """Simula um detector a partir do ground truth: ruído gaussiano nas bordas e falsos negativos."""

    def __init__(self, arquivo, cameras=None, ruido_px=3.0, taxa_falha=0.05, seed=0, **_):
        from .ground_truth import carregar_ground_truth
        gt = carregar_ground_truth(arquivo, cameras)
        self._por_chave = {k: g[["xmin", "ymin", "x2", "y2"]].to_numpy(float)
                           for k, g in gt.groupby(["cam_id", "frame_idx"])}
        self.ruido, self.taxa_falha = ruido_px, taxa_falha
        self.rng = np.random.default_rng(seed)
        self.nome = "gt-simulado"
        if gt.empty:
            raise ValueError(f"Ground truth vazio para as câmeras {cameras}")
        self._n_frames = int(gt.frame_idx.max()) + 1

    def __call__(self, pacotes: list[FramePacket]) -> pd.DataFrame:
        linhas = []
        for p in pacotes:
            if p.frame_idx < 0:
                raise ValueError("DetectorGT precisa de fonte de arquivos (frame_idx conhecido)")
            caixas = self._por_chave.get((p.cam_id, p.frame_idx % self._n_frames), np.zeros((0, 4)))
            h, w = p.frame.shape[:2]
            for x1, y1, x2, y2 in caixas:
                if self.rng.random() < self.taxa_falha:
                    continue
                n = self.rng.normal(0, self.ruido, 4)
                x1, y1 = np.clip(x1 + n[0], 0, w), np.clip(y1 + n[1], 0, h)
                x2, y2 = np.clip(x2 + n[2], 0, w), np.clip(y2 + n[3], 0, h)
                linhas.append(_linha(p, x1, y1, x2, y2, self.rng.uniform(0.5, 0.95)))
        return pd.DataFrame(linhas, columns=COLUNAS_DET)


def criar_detector(cfg: dict):
    d = cfg["detector"]
    if d["tipo"] == "yolo":
        return DetectorYOLO(d["modelo"], d["conf"], d["iou"], d["imgsz"], d["device"])
    if d["tipo"] == "gt":
        g = d["gt"]
        arquivo = g.get("arquivo") or cfg["planta"].get("ground_truth")
        return DetectorGT(arquivo, [c["cam_id"] for c in cfg["cameras"]], g["ruido_px"], g["taxa_falha"], g["seed"])
    raise ValueError(f"Detector desconhecido: {d['tipo']}")
