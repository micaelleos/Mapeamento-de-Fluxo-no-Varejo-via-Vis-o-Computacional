import json

import numpy as np
import pandas as pd

from varejo_cv import analytics as A
from varejo_cv.armazenamento import Banco
from varejo_cv.config import carregar_config
from varejo_cv.fontes import FonteArquivos
from varejo_cv.ground_truth import avaliar_localizacao, carregar_ground_truth, gt_no_mundo
from varejo_cv.pipeline import Processador
from varejo_cv.servicos.ingestao import importar_jsonl
from varejo_cv.servicos.processador import executar


def _cfg(cfg_base, tmp_path):
    import yaml
    p = tmp_path / "cfg.yaml"
    p.write_text(yaml.safe_dump(cfg_base))
    return carregar_config(p)


def test_fonte_arquivos_sincroniza_cameras(cena):
    videos = {c: cena / c / "video.mp4" for c in ["camera_0644", "camera_0645", "camera_0646"]}
    instantes = list(FonteArquivos(videos, fps_amostragem=2, duracao_s=5, ts0=1000.0))
    assert len(instantes) == 10
    for inst in instantes:
        assert len(inst.pacotes) == 3
        assert len({p.frame_idx for p in inst.pacotes}) == 1
    assert np.allclose(np.diff([i.ts for i in instantes]), 0.5)
    assert instantes[0].ts == 1000.0


def test_fonte_arquivos_descarta_camera_que_nao_abre(cena, tmp_path):
    ruim = tmp_path / "camera_0649" / "video.mp4"
    ruim.parent.mkdir()
    ruim.write_bytes(b"isto nao e um video")
    videos = {"camera_0649": ruim, **{c: cena / c / "video.mp4" for c in ["camera_0644", "camera_0645"]}}
    fonte = FonteArquivos(videos, fps_amostragem=2, duracao_s=3, ts0=1000.0)
    instantes = list(fonte)
    assert len(instantes) == 6
    assert all({p.cam_id for p in i.pacotes} == {"camera_0644", "camera_0645"} for i in instantes)
    assert np.allclose(np.diff([i.ts for i in instantes]), 0.5)      # fps veio de um vídeo bom
    assert list(fonte.cameras_com_erro) == ["camera_0649"]


def test_fonte_arquivos_erro_se_nenhuma_camera_abre(tmp_path):
    import pytest
    ruim = tmp_path / "video.mp4"
    ruim.write_bytes(b"lixo")
    with pytest.raises(RuntimeError, match="nenhuma câmera abriu"):
        list(FonteArquivos({"camera_0001": ruim}, fps_amostragem=2, duracao_s=1))


def test_pipeline_conta_pessoas_sem_duplicar(cfg_base, cena, tmp_path):
    cfg = _cfg(cfg_base, tmp_path)
    proc = Processador(cfg)
    gt = gt_no_mundo(carregar_ground_truth(cena / "ground_truth.txt"))
    linhas_sem, linhas_com = [], []
    for inst in FonteArquivos({c["cam_id"]: cena / c["cam_id"] / "video.mp4" for c in cfg["cameras"]}, 2):
        r = proc.processar(inst)
        validas = r.deteccoes[r.deteccoes.valido]
        linhas_sem += [(inst.frame_idx, x, y) for x, y in validas[["x_m", "y_m"]].to_numpy()]
        linhas_com += [(inst.frame_idx, t, x, y) for t, x, y in r.pessoas[["track_id", "x_m", "y_m"]].to_numpy()]
    sem = pd.DataFrame(linhas_sem, columns=["frame_idx", "x_m", "y_m"])
    com = pd.DataFrame(linhas_com, columns=["frame_idx", "track_id", "x_m", "y_m"])
    gt = gt[gt.frame_idx.isin(com.frame_idx.unique())]
    r_sem, _ = avaliar_localizacao(sem, gt)
    r_com, _ = avaliar_localizacao(com, gt)
    assert r_com["mae_contagem"] < 0.3 < r_sem["mae_contagem"]      # a fusão elimina a dupla contagem
    assert r_com["recall@1m"] > 0.95 and r_com["erro_medio_m"] < 0.25
    assert com.track_id.nunique() == gt.obj_id.nunique()            # um ID por pessoa, sem fragmentar


def test_servico_ponta_a_ponta_jsonl_banco_kpis(cfg_base, tmp_path):
    cfg = _cfg(cfg_base, tmp_path)
    resumo = executar(cfg)
    assert resumo["instantes"] == 24
    banco = Banco(tmp_path / "db.sqlite")
    n = importar_jsonl(banco, cfg["saida"]["jsonl"])
    tipos = [json.loads(l)["payload"]["tipo"] for l in open(cfg["saida"]["jsonl"])]
    assert tipos[0] == "cena" and tipos.count("instante") == 24 and "status" in tipos and n == len(tipos)
    cena = banco.cena("teste")
    assert cena["planta"].shape == (120, 200, 3) and len(cena["zonas"]) == 6
    pontos = A.classificar_permanencia(A.filtrar_trilhas_curtas(banco.pontos("teste")))
    kpis, por_zona = A.calcular_kpis(pontos, cena["zonas"])
    assert kpis["visitantes_unicos"] == 6
    assert 0 <= kpis["taxa_engajamento"] <= 1 and kpis["eventos_permanencia"] >= 1
    assert por_zona.visitantes.sum() >= 6


def test_mapa_de_calor_conserva_tempo():
    pts = pd.DataFrame({"ts": np.arange(10) * 0.5, "track_id": 1, "x_m": 5.0, "y_m": 5.0, "dt": 0.5})
    grade, _ = A.mapa_de_calor(pts, (0, 10, 0, 10), res_m=0.25, sigma_m=0.5)
    assert np.isclose(grade.sum() * 0.25 ** 2, 5.0, rtol=1e-3)   # 10 pontos × 0,5 s = 5 pessoa·s


def test_permanencia_detecta_parada():
    t = np.arange(0, 20, 0.5)
    x = np.where(t < 5, t, np.where(t < 12, 5.0, 5 + (t - 12)))   # anda, para 7 s, anda
    pts = pd.DataFrame({"ts": t, "track_id": 1, "x_m": x, "y_m": 0.0})
    r = A.classificar_permanencia(pts, janela_s=1.0, vel_parado=0.3, min_s=3.0)
    parado = r[r.estado == "permanencia"].ts
    assert parado.min() >= 5 and parado.max() <= 12.5 and r.evento_id.max() >= 0
