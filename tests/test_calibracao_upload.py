import json
from pathlib import Path

import numpy as np
import pytest

from varejo_cv.calibracao import (calib_de_armazenada, calib_de_upload, calib_para_dict, carregar_calibracao_nvidia,
                                  projetar_pontos)


def _nvidia(cena):
    return json.loads((cena / "calibration_2025_format.json").read_text())


def test_aceita_nvidia_e_homografia(cena):
    c, fmt = calib_de_upload(_nvidia(cena), "camera_0644")
    assert fmt == "nvidia" and c.cam_id == "camera_0644"
    h = {"cam_id": "camera_0644", "largura": c.largura, "altura": c.altura, "H_img2piso": c.H_img2piso.tolist()}
    c2, fmt2 = calib_de_upload(h, "644")
    assert fmt2 == "homografia" and np.allclose(c2.H_img2piso, c.H_img2piso)


@pytest.mark.parametrize("dados,cam,trecho", [
    ([1, 2], "camera_0644", "objeto JSON"),
    ({"x": 1}, "camera_0644", "não reconhecido"),
    ({"H_img2piso": [[1, 0], [0, 1]]}, "camera_0644", "3x3"),
    ({"H_img2piso": [[1, 0, 0], [0, 1, 0], [0, 0, 0]]}, "camera_0644", "singular"),
    ({"cam_id": "camera_0001", "H_img2piso": np.eye(3).tolist()}, "camera_0644", "camera_0001"),
])
def test_rejeita_invalidos(dados, cam, trecho):
    with pytest.raises(ValueError, match=trecho):
        calib_de_upload(dados, cam)


def test_camera_ausente_no_nvidia(cena):
    with pytest.raises(ValueError, match="não está no arquivo"):
        calib_de_upload(_nvidia(cena), "camera_9999")


def test_ida_e_volta_armazenada_preserva_projecao(cena):
    c = carregar_calibracao_nvidia(cena / "calibration_2025_format.json")["camera_0645"]
    d = calib_para_dict(c)
    assert len(d["H_img2piso"]) == 9
    c2 = calib_de_armazenada("camera_0645", json.loads(json.dumps(d)))
    pts = [[100, 400], [500, 300]]
    assert np.allclose(projetar_pontos(c.H_img2piso, pts)[0], projetar_pontos(c2.H_img2piso, pts)[0])


def test_aceita_calibration_json_por_camera_mtmc2024():
    """camera_0644/calibration.json da scene_071 (MTMC_Tracking_2024): só 'homography matrix', sem id."""
    dados = json.loads((Path(__file__).parent / "fixtures" / "scene071_camera_0644_calibration.json").read_text())
    c, fmt = calib_de_upload(dados, "camera_0644")
    assert fmt == "nvidia_2024" and c.cam_id == "camera_0644" and (c.largura, c.altura) == (1920, 1080)
    # mesmos pontos que calibration_2025_format.json da scene_071 dá para essa câmera
    xy, w = projetar_pontos(c.H_img2piso, [[960, 972], [400, 900], [1500, 700]])
    assert np.all(w > 0)
    assert np.allclose(xy, [[7.42187815, 6.81773708], [6.51547425, 9.74666203], [12.10339361, 5.26782577]])
    # só a matriz de projeção 3x4 também serve
    so_p = {"camera projection matrix": dados["camera projection matrix"]}
    c2, _ = calib_de_upload(so_p, "644")
    assert np.allclose(projetar_pontos(c2.H_img2piso, [[960, 972]])[0], xy[:1])
