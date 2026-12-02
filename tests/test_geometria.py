import numpy as np
import pandas as pd

from varejo_cv.calibracao import (calcular_homografia, carregar_calibracao_nvidia, normalizar_cam_id,
                                  projetar_pontos)
from varejo_cv.geometria import fundir_multicamera
from varejo_cv.rastreamento import RastreadorPlanta


def test_normalizar_cam_id():
    assert normalizar_cam_id("Camera_0644") == normalizar_cam_id(644) == "camera_0644"
    assert normalizar_cam_id("entrada") == "entrada"


def test_projecao_ida_e_volta(cena):
    calibs = carregar_calibracao_nvidia(cena / "calibration_2025_format.json")
    piso = np.array([[5.0, 4.0], [10.0, 6.0], [15.0, 8.0]])
    for c in calibs.values():
        px, w_img = projetar_pontos(c.H_piso2img, piso)
        de_volta, w = projetar_pontos(c.H_img2piso, px)
        assert np.allclose(de_volta, piso, atol=1e-6)
        assert (w_img > 0).all() and (w > 0).all()          # pontos à frente da câmera


def test_pixel_acima_do_horizonte_e_invalido(cena):
    c = carregar_calibracao_nvidia(cena / "calibration_2025_format.json")["camera_0644"]
    _, w = projetar_pontos(c.H_img2piso, [[c.largura / 2, 0]])   # topo da imagem olha para o céu
    assert w[0] <= 0


def test_escalar_para_substream(cena):
    c = carregar_calibracao_nvidia(cena / "calibration_2025_format.json")["camera_0645"]
    px, _ = projetar_pontos(c.H_piso2img, [[10.0, 6.0]])
    menor = c.escalar_para(c.largura // 2, c.altura // 2)
    xy, _ = projetar_pontos(menor.H_img2piso, px / 2)
    assert np.allclose(xy, [[10.0, 6.0]], atol=1e-6)


def test_calcular_homografia_recupera_h(cena):
    c = carregar_calibracao_nvidia(cena / "calibration_2025_format.json")["camera_0646"]
    piso = np.array([[6, 3], [16, 3], [16, 10], [6, 10], [11, 6.5]], float)
    px, _ = projetar_pontos(c.H_piso2img, piso)
    H = calcular_homografia(px, piso)
    teste = np.array([[8.0, 5.0], [14.0, 9.0]])
    px_t, _ = projetar_pontos(c.H_piso2img, teste)
    xy, w = projetar_pontos(H, px_t)
    assert np.allclose(xy, teste, atol=1e-3) and (w > 0).all()


def test_fusao_remove_duplicatas_e_respeita_camera():
    det = pd.DataFrame({
        "cam_id": ["a", "b", "c", "a", "a"],
        "x_m": [5.0, 5.2, 4.9, 9.0, 9.4],     # 3 câmeras veem a pessoa em (5,?) ; "a" vê 2 pessoas em (9,?)
        "y_m": [5.0, 5.1, 4.8, 2.0, 2.1],
        "conf": [0.9, 0.8, 0.7, 0.9, 0.9],
    })
    f = fundir_multicamera(det, dist_max=1.0)
    assert len(f) == 3                                     # não funde as duas detecções da câmera "a"
    assert sorted(f.n_cameras.tolist()) == [1, 1, 3]


def test_rastreador_mantem_ids():
    r = RastreadorPlanta(gate_m=1.0, max_idade_s=1.0)
    ids = []
    for k in range(10):
        t = k * 0.5
        ids.append([i for i, _, _ in r.atualizar(t, [[1 + 0.6 * t, 1.0], [8.0, 5 - 0.6 * t]])])
    assert all(x == ids[0] for x in ids) and len(set(ids[0])) == 2
    r.atualizar(10.0, [[1.0, 1.0]])                        # muito depois: trilhas antigas expiraram
    assert len(r.trilhas) == 1
