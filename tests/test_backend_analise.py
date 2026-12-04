import numpy as np
import pytest

from varejo_cv import analytics as A
from varejo_cv.armazenamento import Banco
from varejo_cv.backend.analise import analisar
from varejo_cv.backend.estado import EstadoLoja
from varejo_cv.backend.repositorio import RepositorioMemoria
from varejo_cv.servicos.ingestao import importar_jsonl
from varejo_cv.servicos.processador import executar

from conftest import carregar_cfg


def _backend_com_dados(cfg_backend, mensagens_loja, repo=None):
    repo = repo or RepositorioMemoria()
    e = EstadoLoja("teste", cfg_backend, repo)
    e.receber_cena(mensagens_loja.do_tipo("cena")[0])
    for p in mensagens_loja.do_tipo("deteccoes"):
        e.receber_deteccoes(p)
    e.fechar()
    return e, repo


def _analise(e, de=0.0, ate=1e12):
    return analisar(e.documentos_periodo(de, ate), e.parametros, e._zonas_efetivas(e.limites), e.limites, de, ate)


def test_analise_paridade_streamlit(cfg_base, cfg_backend, mensagens_loja, tmp_path):
    e, _ = _backend_com_dados(cfg_backend, mensagens_loja)
    novo = _analise(e)

    # Caminho legado (Streamlit): processador inteiro → JSONL → Banco SQLite → mesma sequência do app.py
    cfg_legado = carregar_cfg(dict(cfg_base, zonas=cfg_backend["zonas"]), tmp_path, "legado.yaml")
    executar(cfg_legado)
    banco = Banco(tmp_path / "legado.sqlite")
    importar_jsonl(banco, cfg_legado["saida"]["jsonl"])
    an = cfg_legado["analytics"]
    pontos = A.filtrar_trilhas_curtas(banco.pontos("teste"), an["min_pontos_trilha"])
    pontos = A.classificar_permanencia(pontos, an["janela_vel_s"], an["vel_parado_m_s"], an["permanencia_min_s"])
    kpis, por_zona = A.calcular_kpis(pontos, cfg_backend["zonas"])
    instantes = banco.instantes("teste")

    for k in ["visitantes_unicos", "tempo_medio_na_cena_s", "dwell_medio_s", "taxa_engajamento",
              "eventos_permanencia", "distancia_media_m"]:
        assert novo["kpis"][k] == pytest.approx(kpis[k], rel=0.01, abs=1e-6), k
    assert novo["kpis"]["ocupacao_media"] == pytest.approx(instantes.n_pessoas.mean(), rel=0.01)
    assert novo["kpis"]["ocupacao_pico"] == instantes.n_pessoas.max()
    zonas_novo = {z["zona"]: z["visitantes"] for z in novo["por_zona"]}
    assert zonas_novo == por_zona.visitantes.astype(int).to_dict()

    # Mapas de calor: as três visões do app.py (total, trânsito, permanência)
    limites = e.limites
    for chave, sel in [("heatmap", pontos), ("heatmap_transito", pontos[pontos.estado == "transito"]),
                       ("heatmap_permanencia", pontos[pontos.estado == "permanencia"])]:
        grade, _ = A.mapa_de_calor(sel, limites, an["res_grade_m"], an["sigma_m"])
        g = np.asarray(novo[chave]["grade"])
        # os pontos dos dois caminhos diferem um pouco (como nos KPIs): compara massa e forma, não célula a célula
        assert g.sum() == pytest.approx(grade.sum(), rel=0.01), chave
        assert np.corrcoef(g.ravel(), grade.ravel())[0, 1] > 0.99, chave


def test_periodo_vazio_retorna_zeros(cfg_backend):
    e = EstadoLoja("teste", cfg_backend, RepositorioMemoria())
    r = analisar([], e.parametros, {"A": [0, 1, 0, 1]}, (0, 20, 0, 12), 0, 100)
    assert r["kpis"]["visitantes_unicos"] == 0 and r["kpis"]["ocupacao_pico"] == 0
    assert r["por_zona"][0]["visitantes"] == 0
    assert r["heatmap"]["max"] == r["heatmap_transito"]["max"] == r["heatmap_permanencia"]["max"] == 0.0
    assert r["ocupacao_serie"]["ts"] == []


def test_mudar_zonas_muda_resultado_e_versao(cfg_backend, mensagens_loja):
    e, repo = _backend_com_dados(cfg_backend, mensagens_loja)
    antes, v0 = _analise(e), e.versao
    repo.salvar_config("teste", {"zonas": {"Tudo": [0, 20, 0, 12]}})
    depois = _analise(e)
    assert e.versao != v0
    assert [z["zona"] for z in depois["por_zona"]] == ["Tudo"] != [z["zona"] for z in antes["por_zona"]]
    repo.salvar_config("teste", {"parametros": {"vel_parado_m_s": 99}})      # fora da faixa: ignorado
    assert e.parametros["vel_parado_m_s"] == cfg_backend["analytics"]["vel_parado_m_s"]


def test_sessoes_diferentes_nao_colidem(cfg_backend, mensagens_loja):
    repo = RepositorioMemoria()
    e, _ = _backend_com_dados(cfg_backend, mensagens_loja, repo)
    uma = _analise(e)["kpis"]["visitantes_unicos"]
    desloc = 10_000.0
    cena = dict(mensagens_loja.do_tipo("cena")[0])
    cena["sessao"] += 1
    e.receber_cena(cena)
    for p in mensagens_loja.do_tipo("deteccoes"):
        e.receber_deteccoes(dict(p, sessao=cena["sessao"], ts=p["ts"] + desloc))
    e.fechar()
    assert _analise(e)["kpis"]["visitantes_unicos"] == 2 * uma


def test_heatmap_e_serie(cfg_backend, mensagens_loja):
    e, _ = _backend_com_dados(cfg_backend, mensagens_loja)
    r = _analise(e)
    g = np.asarray(r["heatmap"]["grade"])
    assert g.shape == (48, 80) and r["heatmap"]["max"] > 0
    gt, gp = np.asarray(r["heatmap_transito"]["grade"]), np.asarray(r["heatmap_permanencia"]["grade"])
    assert gt.shape == gp.shape == g.shape
    assert r["heatmap_transito"]["max"] > 0 and r["heatmap_permanencia"]["max"] > 0
    assert gt + gp == pytest.approx(g, abs=2e-3)            # trânsito + permanência = total
    assert r["heatmap_transito"]["extent"] == r["heatmap_permanencia"]["extent"] == r["heatmap"]["extent"]
    assert r["ocupacao_serie"]["freq"] == "10s" and len(r["ocupacao_serie"]["ts"]) >= 1
