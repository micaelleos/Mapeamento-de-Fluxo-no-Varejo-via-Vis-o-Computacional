"""Métricas de varejo a partir dos pontos de trajetória.

Entrada padrão: DataFrame com ``ts`` (segundos), ``track_id``, ``x_m``, ``y_m``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter


def filtrar_trilhas_curtas(pontos: pd.DataFrame, min_pontos=4) -> pd.DataFrame:
    tamanho = pontos.groupby("track_id")["ts"].transform("size")
    return pontos[tamanho >= min_pontos].reset_index(drop=True)


def classificar_permanencia(pontos: pd.DataFrame, janela_s=2.0, vel_parado=0.3, min_s=3.0) -> pd.DataFrame:
    """Adiciona ``dt``, ``velocidade_m_s``, ``estado`` (transito/permanencia) e ``evento_id``."""
    colunas = ["dt", "velocidade_m_s", "estado", "evento_id"]
    if pontos.empty:
        return pontos.assign(**{c: pd.Series(dtype=float if c != "estado" else object) for c in colunas})
    partes = []
    for _, g in pontos.sort_values(["track_id", "ts"]).groupby("track_id"):
        g = g.copy()
        t = g["ts"].to_numpy(float)
        xy = g[["x_m", "y_m"]].to_numpy(float)
        dt = np.diff(t, prepend=t[0])
        dt[0] = np.median(np.diff(t)) if len(t) > 1 else 0.0
        t_ant = np.maximum(t - janela_s, t[0])
        x_ant, y_ant = np.interp(t_ant, t, xy[:, 0]), np.interp(t_ant, t, xy[:, 1])
        vel = np.hypot(xy[:, 0] - x_ant, xy[:, 1] - y_ant) / np.maximum(t - t_ant, 1e-6)
        if len(t) > 1:
            vel[0] = vel[1]
        parado = vel < vel_parado
        bloco = np.cumsum(np.r_[True, parado[1:] != parado[:-1]])
        estado = np.array(["transito"] * len(g), dtype=object)
        evento = np.full(len(g), -1)
        for b in np.unique(bloco[parado]):
            m = bloco == b
            if t[m].max() - t[m].min() + dt[m][0] >= min_s:
                estado[m], evento[m] = "permanencia", b
        g["dt"], g["velocidade_m_s"], g["estado"], g["evento_id"] = dt, vel, estado, evento
        partes.append(g)
    return pd.concat(partes, ignore_index=True)


def mapa_de_calor(pontos: pd.DataFrame, limites, res_m=0.25, sigma_m=0.5, peso="dt"):
    """Grade [ny, nx] em pessoa·s/m² suavizada + extent [xmin, xmax, ymin, ymax]. Linha 0 = y mínimo."""
    xmin, xmax, ymin, ymax = limites
    bx = np.arange(xmin, xmax + res_m, res_m)
    by = np.arange(ymin, ymax + res_m, res_m)
    if pontos.empty:
        return np.zeros((len(by) - 1, len(bx) - 1)), [bx[0], bx[-1], by[0], by[-1]]
    w = pontos[peso].to_numpy(float) if (peso and peso in pontos) else None
    grade, _, _ = np.histogram2d(pontos["y_m"], pontos["x_m"], bins=[by, bx], weights=w)
    return gaussian_filter(grade / res_m ** 2, sigma=sigma_m / res_m), [bx[0], bx[-1], by[0], by[-1]]


def zonas_em_grade(limites, nx=3, ny=2) -> dict[str, list[float]]:
    xmin, xmax, ymin, ymax = limites
    xs, ys = np.linspace(xmin, xmax, nx + 1), np.linspace(ymin, ymax, ny + 1)
    return {f"Z{j * nx + i + 1}": [float(xs[i]), float(xs[i + 1]), float(ys[j]), float(ys[j + 1])]
            for j in range(ny) for i in range(nx)}


def atribuir_zona(pontos: pd.DataFrame, zonas: dict) -> pd.Series:
    zona = pd.Series(None, index=pontos.index, dtype=object)
    for nome, (x0, x1, y0, y1) in zonas.items():
        m = pontos.x_m.between(x0, x1) & pontos.y_m.between(y0, y1) & zona.isna()
        zona[m] = nome
    return zona


def ocupacao(pontos: pd.DataFrame, freq: str | None = None) -> pd.Series:
    """Pessoas simultâneas por instante (ou média por janela ``freq``, ex.: '1min')."""
    s = pontos.groupby("ts")["track_id"].nunique()
    if freq:
        s.index = pd.to_datetime(s.index, unit="s")
        s = s.resample(freq).mean()
    return s


def calcular_kpis(pontos: pd.DataFrame, zonas: dict) -> tuple[dict, pd.DataFrame]:
    """KPIs gerais + tabela por zona. ``pontos`` precisa ter passado por ``classificar_permanencia``."""
    if pontos.empty:
        return {"visitantes_unicos": 0}, pd.DataFrame()
    tr = pontos.copy()
    tr["zona"] = atribuir_zona(tr, zonas)
    perm = tr.estado == "permanencia"
    por_trilha = tr.groupby("track_id").agg(inicio=("ts", "min"), fim=("ts", "max"))
    por_trilha["tempo_perm"] = tr[perm].groupby("track_id")["dt"].sum().reindex(por_trilha.index).fillna(0)
    distancias = tr.sort_values("ts").groupby("track_id")[["x_m", "y_m"]].apply(
        lambda g: float(np.hypot(*np.diff(g.to_numpy(), axis=0).T).sum()) if len(g) > 1 else 0.0)
    eventos = tr[tr.evento_id >= 0].groupby(["track_id", "evento_id"])["dt"].sum()
    ocup = ocupacao(tr)
    kpis = {
        "visitantes_unicos": int(tr.track_id.nunique()),
        "ocupacao_media": float(ocup.mean()),
        "ocupacao_pico": int(ocup.max()),
        "tempo_medio_na_cena_s": float((por_trilha.fim - por_trilha.inicio).mean()),
        "distancia_media_m": float(distancias.mean()),
        "velocidade_media_m_s": float(tr.loc[~perm, "velocidade_m_s"].mean()) if (~perm).any() else 0.0,
        "taxa_engajamento": float((por_trilha.tempo_perm > 0).mean()),
        "eventos_permanencia": int(len(eventos)),
        "dwell_medio_s": float(eventos.mean()) if len(eventos) else 0.0,
    }
    z = tr.dropna(subset=["zona"])
    por_zona = z.groupby("zona").agg(visitantes=("track_id", "nunique"), tempo_total_s=("dt", "sum"))
    por_zona["engajados"] = z[z.estado == "permanencia"].groupby("zona")["track_id"].nunique() \
        .reindex(por_zona.index).fillna(0).astype(int)
    por_zona["conversao_parada"] = por_zona.engajados / por_zona.visitantes
    por_zona["tempo_medio_por_visitante_s"] = por_zona.tempo_total_s / por_zona.visitantes
    return kpis, por_zona.reindex(list(zonas)).fillna(0)


def interpolar_trilhas(pontos: pd.DataFrame, fps=5.0) -> pd.DataFrame:
    """Reamostra as trilhas numa grade de tempo comum (para animações)."""
    if pontos.empty:
        return pontos
    grade = np.round(np.arange(pontos.ts.min(), pontos.ts.max() + 1e-9, 1.0 / fps), 4)
    partes = []
    for tid, g in pontos.sort_values("ts").groupby("track_id"):
        t = g.ts.to_numpy(float)
        tt = grade[(grade >= t[0]) & (grade <= t[-1])]
        if not len(tt):
            continue
        idx = np.abs(t[None, :] - tt[:, None]).argmin(axis=1)
        estado = g["estado"].to_numpy()[idx] if "estado" in g else np.array(["transito"] * len(tt))
        partes.append(pd.DataFrame({"ts": tt, "track_id": tid, "x_m": np.interp(tt, t, g.x_m),
                                    "y_m": np.interp(tt, t, g.y_m), "estado": estado}))
    return pd.concat(partes, ignore_index=True) if partes else pontos.iloc[:0]
