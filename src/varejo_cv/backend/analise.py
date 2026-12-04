"""Análise de um período a partir dos documentos de minuto.

Mesma sequência e parâmetros do ``dashboard/app.py`` (Streamlit), para dar os mesmos números:
``filtrar_trilhas_curtas`` → ``classificar_permanencia`` → ``calcular_kpis`` → ``mapa_de_calor``; a
ocupação vem dos instantes (inclui instantes sem ninguém).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import analytics as A
from .estado import TRACK_SESSAO

KPIS_ZERADOS = {"visitantes_unicos": 0, "ocupacao_agora": 0, "ocupacao_media": 0.0, "ocupacao_pico": 0,
                "tempo_medio_na_cena_s": 0.0, "dwell_medio_s": 0.0, "taxa_engajamento": 0.0,
                "eventos_permanencia": 0, "distancia_media_m": 0.0, "velocidade_media_m_s": 0.0}
PERIODOS_MIN = (15, 60, 360, 1440)


def documentos_para_dataframes(docs: list[dict], de: float, ate: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    pts, ins = [], []
    for d in docs:
        s = int(d.get("sessao", 0))
        p = np.asarray(d.get("pontos") or [], float).reshape(-1, 4)
        if len(p):
            p = np.c_[p, np.full(len(p), s)]
            pts.append(p)
        i = np.asarray(d.get("instantes") or [], float).reshape(-1, 3)
        if len(i):
            ins.append(i)
    pontos = pd.DataFrame(np.vstack(pts) if pts else np.zeros((0, 5)),
                          columns=["ts", "track_id", "x_m", "y_m", "sessao"])
    pontos = pontos[(pontos.ts >= de) & (pontos.ts <= ate)]
    pontos["track_id"] = (pontos.sessao.astype(np.int64) * TRACK_SESSAO + pontos.track_id.astype(np.int64))
    pontos = pontos.drop(columns="sessao").drop_duplicates(["ts", "track_id"]).sort_values("ts")
    instantes = pd.DataFrame(np.vstack(ins) if ins else np.zeros((0, 3)), columns=["ts", "n_pessoas", "n_det"])
    instantes = instantes[(instantes.ts >= de) & (instantes.ts <= ate)].drop_duplicates("ts").sort_values("ts")
    return pontos.reset_index(drop=True), instantes.reset_index(drop=True)


def analisar(docs: list[dict], parametros: dict, zonas: dict, limites, de: float, ate: float) -> dict:
    pontos, instantes = documentos_para_dataframes(docs, de, ate)
    pontos = A.filtrar_trilhas_curtas(pontos, int(parametros["min_pontos_trilha"])) if len(pontos) else pontos
    pontos = A.classificar_permanencia(pontos, parametros["janela_vel_s"], parametros["vel_parado_m_s"],
                                       parametros["permanencia_min_s"])
    kpis_calc, por_zona = A.calcular_kpis(pontos, zonas)
    kpis = {**KPIS_ZERADOS, **{k: _num(v) for k, v in kpis_calc.items()}}
    if len(instantes):
        kpis["ocupacao_agora"] = int(instantes.n_pessoas.iloc[-1])
        kpis["ocupacao_media"] = float(instantes.n_pessoas.mean())
        kpis["ocupacao_pico"] = int(instantes.n_pessoas.max())
    else:
        kpis.update(ocupacao_agora=0, ocupacao_media=0.0, ocupacao_pico=0)

    tabela = []
    if len(por_zona):
        for zona, r in por_zona.iterrows():
            tabela.append({"zona": zona, "visitantes": int(r.visitantes), "engajados": int(r.engajados),
                           "conversao_parada": _num(r.conversao_parada), "tempo_total_s": _num(r.tempo_total_s),
                           "tempo_medio_por_visitante_s": _num(r.tempo_medio_por_visitante_s)})
    else:
        tabela = [{"zona": z, "visitantes": 0, "engajados": 0, "conversao_parada": 0.0, "tempo_total_s": 0.0,
                   "tempo_medio_por_visitante_s": 0.0} for z in zonas]

    serie = {"freq": None, "ts": [], "pessoas": []}
    if len(instantes):
        freq = "10s" if (instantes.ts.max() - instantes.ts.min()) < 1800 else "1min"
        s = instantes.set_index(pd.to_datetime(instantes.ts, unit="s"))["n_pessoas"].resample(freq).mean().dropna()
        serie = {"freq": freq, "ts": [round(t.timestamp(), 3) for t in s.index],
                 "pessoas": [round(float(v), 3) for v in s.to_numpy()]}

    # Mesmas três visões do dashboard/app.py: total, trânsito (andando) e permanência (paradas)
    mapas = {"heatmap": None, "heatmap_transito": None, "heatmap_permanencia": None}
    if limites:
        tem = len(pontos) > 0
        selecoes = {"heatmap": pontos,
                    "heatmap_transito": pontos[pontos.estado == "transito"] if tem else pontos,
                    "heatmap_permanencia": pontos[pontos.estado == "permanencia"] if tem else pontos}
        for chave, sel in selecoes.items():
            mapas[chave] = _heatmap(sel, limites, parametros)
    return {"de": float(de), "ate": float(ate), "kpis": kpis, "por_zona": tabela, "zonas": zonas,
            "ocupacao_serie": serie, **mapas}


def _heatmap(pontos, limites, parametros) -> dict:
    grade, extent = A.mapa_de_calor(pontos, limites, parametros["res_grade_m"], parametros["sigma_m"])
    return {"res_m": float(parametros["res_grade_m"]), "extent": [float(v) for v in extent],
            "unidade": "pessoa·s/m²", "grade": np.round(grade, 3).tolist(),
            "max": float(grade.max()) if grade.size else 0.0}


def _num(v):
    if v is None:
        return 0.0
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    if not np.isfinite(f):
        return 0.0
    return int(f) if float(f).is_integer() and isinstance(v, (int, np.integer)) else f
