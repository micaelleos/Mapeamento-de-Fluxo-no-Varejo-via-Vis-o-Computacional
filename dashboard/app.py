"""Dashboard de fluxo no varejo (Streamlit). Lê o banco alimentado pela ingestão.

    streamlit run dashboard/app.py            # VAREJO_DB=dados/varejo.sqlite por padrão
"""
from __future__ import annotations

import os
import time
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from PIL import Image

from varejo_cv import analytics as A
from varejo_cv.armazenamento import Banco

FUSO = os.environ.get("TZ_DASHBOARD", "America/Sao_Paulo")
st.set_page_config(page_title="Fluxo no Varejo", page_icon="🛒", layout="wide")

COR_CALOR = [[0.0, "rgba(0,0,0,0)"], [0.06, "rgba(40,11,84,0.35)"], [0.25, "rgba(101,21,110,0.6)"],
             [0.5, "rgba(188,55,84,0.75)"], [0.75, "rgba(249,142,9,0.85)"], [1.0, "rgba(252,255,164,0.95)"]]


@st.cache_resource
def banco(caminho: str) -> Banco:
    return Banco(caminho)


def para_datahora(ts) -> pd.Series:
    return pd.to_datetime(ts, unit="s", utc=True).dt.tz_convert(FUSO)


def figura_planta(cena: dict, altura=560) -> go.Figure:
    xmin, xmax, ymin, ymax = cena["limites"]
    fig = go.Figure()
    if cena.get("planta") is not None:
        # a planta tem a linha 0 em y mínimo; o plotly desenha a imagem de cima para baixo
        fig.add_layout_image(source=Image.fromarray(np.flipud(cena["planta"])), x=xmin, y=ymax,
                             sizex=xmax - xmin, sizey=ymax - ymin, xref="x", yref="y",
                             sizing="stretch", layer="below", opacity=0.75)
    fig.update_xaxes(range=[xmin, xmax], title="X (m)", showgrid=False, zeroline=False)
    fig.update_yaxes(range=[ymin, ymax], title="Y (m)", showgrid=False, zeroline=False,
                     scaleanchor="x", scaleratio=1)
    fig.update_layout(height=altura, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="white",
                      legend=dict(orientation="h", y=-0.12))
    return fig


def desenhar_zonas(fig, zonas: dict, kpis_zona: pd.DataFrame | None = None):
    for nome, (x0, x1, y0, y1) in zonas.items():
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=y0, y1=y1, line=dict(color="#1f9bd1", width=2, dash="dash"))
        texto = f"<b>{nome}</b>"
        if kpis_zona is not None and nome in kpis_zona.index:
            z = kpis_zona.loc[nome]
            texto += f"<br>{z.visitantes:.0f} visitantes · {z.conversao_parada:.0%} param"
        fig.add_annotation(x=(x0 + x1) / 2, y=(y0 + y1) / 2, text=texto, showarrow=False,
                           font=dict(color="white", size=12), bgcolor="rgba(0,0,0,0.45)")


def mapa(cena, pontos, titulo, cfg_a, zonas=None, kpis_zona=None):
    grade, ext = A.mapa_de_calor(pontos, cena["limites"], cfg_a["res"], cfg_a["sigma"])
    fig = figura_planta(cena)
    if grade.max() > 0:
        xs = np.linspace(ext[0], ext[1], grade.shape[1] + 1)
        ys = np.linspace(ext[2], ext[3], grade.shape[0] + 1)
        fig.add_trace(go.Heatmap(z=grade, x=(xs[:-1] + xs[1:]) / 2, y=(ys[:-1] + ys[1:]) / 2,
                                 colorscale=COR_CALOR, zmin=0, zsmooth="best",
                                 colorbar=dict(title="pessoa·s/m²"),
                                 hovertemplate="x=%{x:.1f} m, y=%{y:.1f} m<br>%{z:.1f} pessoa·s/m²<extra></extra>"))
    if zonas:
        desenhar_zonas(fig, zonas, kpis_zona)
    fig.update_layout(title=titulo)
    return fig


# ---------------------------------------------------------------- barra lateral
st.sidebar.title("🛒 Fluxo no Varejo")
caminho_db = st.sidebar.text_input("Banco", os.environ.get("VAREJO_DB", "dados/varejo.sqlite"))
if not os.path.exists(caminho_db):
    st.info(f"Banco `{caminho_db}` ainda não existe. Inicie a ingestão e o processador.")
    st.stop()
db = banco(caminho_db)
lojas = db.lojas()
if not lojas:
    st.info("Nenhuma loja enviou dados ainda. Aguardando o processador...")
    time.sleep(3)
    st.rerun()
loja = st.sidebar.selectbox("Loja", lojas)
t_min, t_max = db.intervalo(loja)

modo = st.sidebar.radio("Período", ["Últimos minutos", "Tudo"], horizontal=True)
janela_min = st.sidebar.slider("Janela (min)", 1, 120, 10) if modo == "Últimos minutos" else None
ao_vivo = st.sidebar.toggle("Atualizar automaticamente", value=True)

with st.sidebar.expander("Parâmetros de análise"):
    cfg_a = {
        "vel": st.slider("Velocidade de 'parado' (m/s)", 0.1, 1.0, 0.3, 0.05),
        "dwell": st.slider("Permanência mínima (s)", 1.0, 30.0, 3.0, 0.5),
        "janela": st.slider("Janela da velocidade (s)", 0.5, 5.0, 2.0, 0.5),
        "min_pts": st.slider("Pontos mínimos por trilha", 1, 20, 4),
        "res": st.select_slider("Célula do mapa (m)", [0.1, 0.25, 0.5, 1.0], 0.25),
        "sigma": st.select_slider("Suavização (m)", [0.0, 0.25, 0.5, 1.0], 0.5),
    }


@st.fragment(run_every=5 if ao_vivo else None)
def painel():
    t_fim = db.intervalo(loja)[1] or time.time()
    t_ini = t_fim - janela_min * 60 if janela_min else None
    cena = db.cena(loja)
    if cena is None:
        st.warning("A loja ainda não enviou a mensagem de cena (limites/planta).")
        return
    pontos = A.filtrar_trilhas_curtas(db.pontos(loja, t_ini, t_fim), cfg_a["min_pts"])
    instantes = db.instantes(loja, t_ini, t_fim)
    pontos = A.classificar_permanencia(pontos, cfg_a["janela"], cfg_a["vel"], cfg_a["dwell"])
    zonas = cena["zonas"]
    kpis, kpis_zona = A.calcular_kpis(pontos, zonas)

    inicio_txt = para_datahora(pd.Series([t_ini or t_min])).iloc[0].strftime("%d/%m %H:%M:%S")
    fim_txt = para_datahora(pd.Series([t_fim])).iloc[0].strftime("%d/%m %H:%M:%S")
    st.markdown(f"### {loja} &nbsp;·&nbsp; {inicio_txt} → {fim_txt}")

    c = st.columns(6)
    agora = int(instantes.n_pessoas.iloc[-1]) if len(instantes) else 0
    c[0].metric("Pessoas agora", agora)
    c[1].metric("Visitantes únicos", kpis.get("visitantes_unicos", 0))
    c[2].metric("Ocupação média / pico", f"{instantes.n_pessoas.mean():.1f} / {instantes.n_pessoas.max():.0f}"
                if len(instantes) else "–")
    c[3].metric("Taxa de engajamento", f"{kpis.get('taxa_engajamento', 0):.0%}",
                help="Visitantes com pelo menos uma parada de permanência")
    c[4].metric("Permanência média", f"{kpis.get('dwell_medio_s', 0):.0f} s")
    c[5].metric("Tempo médio na loja", f"{kpis.get('tempo_medio_na_cena_s', 0):.0f} s")

    abas = st.tabs(["🔥 Mapa de calor", "🧭 Trajetórias", "▶️ Animação", "🗂️ Zonas", "📈 Ocupação", "🩺 Sistema"])

    with abas[0]:
        tipo = st.radio("Mapa", ["Ocupação total", "Trânsito", "Permanência"], horizontal=True, key="tipo_mapa")
        sel = {"Ocupação total": pontos,
               "Trânsito": pontos[pontos.estado == "transito"] if len(pontos) else pontos,
               "Permanência": pontos[pontos.estado == "permanencia"] if len(pontos) else pontos}[tipo]
        st.plotly_chart(mapa(cena, sel, f"Mapa de calor · {tipo.lower()}", cfg_a), width="stretch")
        st.caption("Unidade: pessoa·segundo por m². Trânsito = pessoas andando; permanência = paradas "
                   f"≥ {cfg_a['dwell']:.0f} s abaixo de {cfg_a['vel']:.2f} m/s.")

    with abas[1]:
        fig = figura_planta(cena)
        ids = pontos.groupby("track_id").ts.max().sort_values().index[-60:] if len(pontos) else []
        for tid in ids:
            g = pontos[pontos.track_id == tid]
            fig.add_trace(go.Scatter(x=g.x_m, y=g.y_m, mode="lines", line=dict(width=2), opacity=0.8,
                                     name=str(tid), showlegend=False,
                                     hovertemplate=f"trilha {tid}<extra></extra>"))
        perm = pontos[(pontos.estado == "permanencia") & pontos.track_id.isin(ids)] if len(pontos) else pontos
        if len(perm):
            fig.add_trace(go.Scatter(x=perm.x_m, y=perm.y_m, mode="markers", name="permanência",
                                     marker=dict(size=7, color="white", line=dict(color="black", width=1))))
        fig.update_layout(title=f"Últimas {len(ids)} trajetórias (● = permanência)")
        st.plotly_chart(fig, width="stretch")

    with abas[2]:
        ultimos = st.slider("Segundos animados", 10, 300, 60, 10)
        sub = pontos[pontos.ts >= pontos.ts.max() - ultimos] if len(pontos) else pontos
        quadros = A.interpolar_trilhas(sub, fps=2) if len(sub) else sub
        if len(quadros):
            quadros = quadros.assign(t=para_datahora(quadros.ts).dt.strftime("%H:%M:%S"),
                                     trilha=quadros.track_id.astype(str))
            xmin, xmax, ymin, ymax = cena["limites"]
            fig = px.scatter(quadros, x="x_m", y="y_m", animation_frame="t", animation_group="trilha",
                             color="estado", hover_name="trilha", range_x=[xmin, xmax], range_y=[ymin, ymax],
                             color_discrete_map={"transito": "#1f77b4", "permanencia": "#d62728"})
            fig.update_traces(marker=dict(size=14, line=dict(color="black", width=1)))
            base = figura_planta(cena)
            for img in base.layout.images:
                fig.add_layout_image(img)
            fig.update_layout(base.layout.to_plotly_json() | {"updatemenus": fig.layout.updatemenus,
                                                              "sliders": fig.layout.sliders})
            fig.layout.updatemenus[0].buttons[0].args[1]["frame"]["duration"] = 250
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Sem pontos no período.")

    with abas[3]:
        col1, col2 = st.columns([1.4, 1])
        perm = pontos[pontos.estado == "permanencia"] if len(pontos) else pontos
        col1.plotly_chart(mapa(cena, perm, "Permanência por zona", cfg_a, zonas, kpis_zona), width="stretch")
        if len(kpis_zona):
            tabela = kpis_zona.rename(columns={"visitantes": "Visitantes", "engajados": "Pararam",
                                               "conversao_parada": "Conversão de parada",
                                               "tempo_total_s": "Tempo total (s)",
                                               "tempo_medio_por_visitante_s": "Tempo médio (s)"})
            col2.dataframe(tabela.style.format({"Conversão de parada": "{:.0%}", "Tempo total (s)": "{:.0f}",
                                                "Tempo médio (s)": "{:.1f}"}), width="stretch")
            col2.plotly_chart(px.bar(kpis_zona.reset_index(), x="zona", y="conversao_parada",
                                     labels={"conversao_parada": "conversão de parada"}, range_y=[0, 1],
                                     title="Quem passa pela zona e para"), width="stretch")

    with abas[4]:
        if len(instantes):
            serie = instantes.assign(hora=para_datahora(instantes.ts)).set_index("hora")
            freq = "10s" if (instantes.ts.max() - instantes.ts.min()) < 1800 else "1min"
            serie = serie.resample(freq).agg({"n_pessoas": "mean", "n_det": "mean"})
            fig = px.area(serie, y="n_pessoas", labels={"n_pessoas": "pessoas", "hora": ""},
                          title=f"Pessoas simultâneas na loja (média a cada {freq})")
            st.plotly_chart(fig, width="stretch")
            st.caption("Comparando com as vendas do PDV no mesmo horário você obtém a taxa de conversão.")

    with abas[5]:
        s = db.ultimo_status(loja)
        if s:
            idade = time.time() - s["ts"]
            c = st.columns(4)
            c[0].metric("Última mensagem", f"{idade:.0f} s atrás")
            c[1].metric("Latência média / p95", f"{s['lat_ms_media']:.0f} / {s['lat_ms_p95']:.0f} ms")
            c[2].metric("Instantes processados", s["instantes"])
            c[3].metric("Buffer pendente na loja", s.get("buffer_pendentes") or 0)
            st.write(f"Detector: `{s['detector']}`")
            st.dataframe(pd.DataFrame(s["cameras"]).T, width="stretch")
        else:
            st.info("Sem mensagens de status ainda.")


painel()
