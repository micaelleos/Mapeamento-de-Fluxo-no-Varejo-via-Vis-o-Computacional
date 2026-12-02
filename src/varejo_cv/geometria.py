"""Projeção das detecções na planta, fusão multicâmera e reconstrução da planta em vista de topo."""
from __future__ import annotations

import cv2
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from .calibracao import CameraCalib, projetar_pontos


def projetar_deteccoes(det: pd.DataFrame, calibs: dict[str, CameraCalib], limites=None,
                       descartar_pes_cortados=True) -> pd.DataFrame:
    """Adiciona ``x_m``, ``y_m`` (metros) e ``valido`` a cada detecção, usando o ponto dos pés."""
    det = det.copy()
    det["x_m"], det["y_m"], det["valido"] = np.nan, np.nan, False
    if det.empty:
        return det
    for cam, idx in det.groupby("cam_id").groups.items():
        if cam not in calibs:
            continue
        xy, w = projetar_pontos(calibs[cam].H_img2piso, det.loc[idx, ["pe_x", "pe_y"]].to_numpy(float))
        det.loc[idx, "x_m"], det.loc[idx, "y_m"] = xy[:, 0], xy[:, 1]
        det.loc[idx, "valido"] = w > 0
    if limites is not None:
        xmin, xmax, ymin, ymax = limites
        det["valido"] &= det["x_m"].between(xmin, xmax) & det["y_m"].between(ymin, ymax)
    if descartar_pes_cortados:
        det["valido"] &= ~det["pe_cortado"].astype(bool)
    return det


def fundir_multicamera(det_validas: pd.DataFrame, dist_max=1.0) -> pd.DataFrame:
    """
    Junta detecções de câmeras diferentes que caem a até ``dist_max`` metros (mesma pessoa vista por
    várias câmeras). Aglomerativo guloso: une do par mais próximo ao mais distante, desde que os
    grupos não compartilhem câmera e os centróides estejam a ≤ ``dist_max``.
    """
    cols = ["x_m", "y_m", "n_cameras", "cameras", "conf_media"]
    if det_validas.empty:
        return pd.DataFrame(columns=cols)
    xy = det_validas[["x_m", "y_m"]].to_numpy(float)
    cams = det_validas["cam_id"].to_numpy()
    confs = det_validas["conf"].to_numpy(float)
    n = len(xy)
    pai = list(range(n))
    membros = {i: [i] for i in range(n)}
    cams_grupo = {i: {cams[i]} for i in range(n)}

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    D = cdist(xy, xy)
    ii, jj = np.where(np.triu(D <= dist_max, k=1) & (cams[:, None] != cams[None, :]))
    for k in np.argsort(D[ii, jj], kind="stable"):
        a, b = raiz(ii[k]), raiz(jj[k])
        if a == b or cams_grupo[a] & cams_grupo[b]:
            continue
        ca = np.average(xy[membros[a]], axis=0, weights=confs[membros[a]])
        cb = np.average(xy[membros[b]], axis=0, weights=confs[membros[b]])
        if np.linalg.norm(ca - cb) > dist_max:
            continue
        pai[b] = a
        membros[a] += membros.pop(b)
        cams_grupo[a] |= cams_grupo.pop(b)

    linhas = []
    for m in membros.values():
        pos = np.average(xy[m], axis=0, weights=confs[m])
        linhas.append((pos[0], pos[1], len(m), ",".join(sorted(cams[m])), float(confs[m].mean())))
    return pd.DataFrame(linhas, columns=cols)


def calcular_limites(xy, margem=1.0, q=0.5) -> tuple[float, float, float, float]:
    """(xmin, xmax, ymin, ymax) em metros que contém a área útil (percentis q e 100-q + margem)."""
    xy = np.asarray(xy, dtype=float).reshape(-1, 2)
    xy = xy[np.isfinite(xy).all(axis=1)]
    lo, hi = np.percentile(xy, q, axis=0), np.percentile(xy, 100 - q, axis=0)
    return (float(lo[0] - margem), float(hi[0] + margem), float(lo[1] - margem), float(hi[1] + margem))


def limites_do_campo_de_visao(calibs: dict[str, CameraCalib], margem=0.5, prof_max=None):
    """Limites a partir da área de piso que as câmeras enxergam (metade inferior de cada imagem)."""
    pts = []
    for c in calibs.values():
        u, v = np.meshgrid(np.linspace(0, c.largura, 20), np.linspace(c.altura * 0.45, c.altura, 10))
        xy, w = projetar_pontos(c.H_img2piso, np.c_[u.ravel(), v.ravel()])
        ok = w > 0
        if prof_max is not None and c.centro_optico is not None:
            ok &= np.linalg.norm(xy - c.centro_optico[:2], axis=1) <= prof_max
        pts.append(xy[ok])
    return calcular_limites(np.vstack(pts), margem, q=2)


def gerar_planta_de_fundo(frames: dict[str, np.ndarray], calibs: dict[str, CameraCalib], limites,
                          px_por_m=20) -> np.ndarray:
    """
    Mosaico em vista de topo (BGR). Para cada ponto do piso usa a câmera mais próxima (menor
    profundidade). Linha 0 da imagem = y mínimo.
    """
    xmin, xmax, ymin, ymax = limites
    W, H = int((xmax - xmin) * px_por_m), int((ymax - ymin) * px_por_m)
    X, Y = np.meshgrid(xmin + (np.arange(W) + 0.5) / px_por_m, ymin + (np.arange(H) + 0.5) / px_por_m)
    pontos = np.stack([X, Y, np.ones_like(X)], axis=-1)
    saida = np.full((H, W, 3), 235, dtype=np.uint8)
    melhor = np.full((H, W), np.inf)
    for cam, img in frames.items():
        if cam not in calibs:
            continue
        c = calibs[cam]
        proj = pontos @ c.H_piso2img.T
        lam = proj[..., 2]
        with np.errstate(divide="ignore", invalid="ignore"):
            u = proj[..., 0] / lam * (img.shape[1] / c.largura)
            v = proj[..., 1] / lam * (img.shape[0] / c.altura)
        # profundidade relativa (comparável entre câmeras só se H vier de K[R|t]; senão usa |λ|)
        prof = lam / np.linalg.norm(c.H_piso2img[2]) if c.Rt is None else lam
        ok = (lam > 0) & (u >= 0) & (u < img.shape[1] - 1) & (v >= 0) & (v < img.shape[0] - 1) & (prof < melhor)
        amostra = cv2.remap(img, np.nan_to_num(u).astype(np.float32), np.nan_to_num(v).astype(np.float32),
                            cv2.INTER_LINEAR)
        saida[ok] = amostra[ok]
        melhor[ok] = prof[ok]
    return saida
