"""Leitura do ground_truth.txt (formato MTMC 2024) e métricas de avaliação contra ele."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

from .calibracao import normalizar_cam_id

COLUNAS_GT = ["cam_id", "obj_id", "frame_idx", "xmin", "ymin", "w", "h", "x_m", "y_m"]


def carregar_ground_truth(caminho_txt, cameras=None, frame_ini=None, frame_fim=None,
                          chunksize=1_000_000) -> pd.DataFrame:
    """``camera_id obj_id frame_id xmin ymin largura altura xworld yworld``, lido em blocos."""
    cams_num = None if cameras is None else {int(re.findall(r"\d+", c)[-1]) for c in cameras}
    partes = []
    for bloco in pd.read_csv(caminho_txt, sep=r"\s+", header=None, names=COLUNAS_GT, chunksize=chunksize):
        m = np.ones(len(bloco), dtype=bool)
        if cams_num is not None:
            m &= bloco["cam_id"].isin(cams_num).to_numpy()
        if frame_ini is not None:
            m &= (bloco["frame_idx"] >= frame_ini).to_numpy()
        if frame_fim is not None:
            m &= (bloco["frame_idx"] < frame_fim).to_numpy()
        if m.any():
            partes.append(bloco[m])
    gt = pd.concat(partes, ignore_index=True) if partes else pd.DataFrame(columns=COLUNAS_GT)
    gt["cam_id"] = gt["cam_id"].map(normalizar_cam_id)
    gt["x2"] = gt["xmin"] + gt["w"]
    gt["y2"] = gt["ymin"] + gt["h"]
    return gt


def gt_no_mundo(gt: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por (frame, pessoa)."""
    return gt.groupby(["frame_idx", "obj_id"], as_index=False)[["x_m", "y_m"]].first()


def _iou(a, b):
    x1 = np.maximum(a[:, None, 0], b[None, :, 0]); y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2]); y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda c: (c[:, 2] - c[:, 0]) * (c[:, 3] - c[:, 1])
    return inter / (area(a)[:, None] + area(b)[None, :] - inter + 1e-9)


def avaliar_deteccao_2d(det: pd.DataFrame, gt: pd.DataFrame, iou_min=0.5) -> pd.DataFrame:
    """Precisão e recall por câmera, casando caixas por IoU (algoritmo Húngaro)."""
    linhas, frames_det = [], set(det.frame_idx)
    for (cam, f), g in gt.groupby(["cam_id", "frame_idx"]):
        if f not in frames_det:
            continue
        d = det[(det.cam_id == cam) & (det.frame_idx == f)]
        tp = 0
        if len(d):
            m = _iou(d[["x1", "y1", "x2", "y2"]].to_numpy(float), g[["xmin", "ymin", "x2", "y2"]].to_numpy(float))
            r, c = linear_sum_assignment(-m)
            tp = int((m[r, c] >= iou_min).sum())
        linhas.append((cam, tp, len(d) - tp, len(g) - tp))
    df = pd.DataFrame(linhas, columns=["cam_id", "tp", "fp", "fn"]).groupby("cam_id").sum()
    df.loc["TOTAL"] = df.sum()
    df["precisao"] = df.tp / (df.tp + df.fp).clip(lower=1)
    df["recall"] = df.tp / (df.tp + df.fn).clip(lower=1)
    return df


def avaliar_localizacao(pessoas: pd.DataFrame, gt_mundo: pd.DataFrame, dist_max=1.0):
    """Casa pessoas previstas com o GT no piso, por frame. Retorna (resumo, por_frame)."""
    linhas, erros = [], []
    gt_por_frame = dict(tuple(gt_mundo.groupby("frame_idx")))
    for f, p in pessoas.groupby("frame_idx"):
        g = gt_por_frame.get(f, gt_mundo.iloc[:0])
        tp = 0
        if len(p) and len(g):
            D = cdist(p[["x_m", "y_m"]].to_numpy(float), g[["x_m", "y_m"]].to_numpy(float))
            r, c = linear_sum_assignment(D)
            ok = D[r, c] <= dist_max
            tp = int(ok.sum()); erros += D[r, c][ok].tolist()
        linhas.append((f, len(p), len(g), tp))
    pf = pd.DataFrame(linhas, columns=["frame_idx", "n_pred", "n_gt", "tp"])
    resumo = {
        "precisao@1m": pf.tp.sum() / max(pf.n_pred.sum(), 1),
        "recall@1m": pf.tp.sum() / max(pf.n_gt.sum(), 1),
        "erro_medio_m": float(np.mean(erros)) if erros else float("nan"),
        "mae_contagem": float((pf.n_pred - pf.n_gt).abs().mean()) if len(pf) else float("nan"),
    }
    return resumo, pf
