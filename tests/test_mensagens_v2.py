import numpy as np
import pandas as pd
import pytest

from varejo_cv.mensagens import (ler_cena_loja, ler_comando, ler_deteccoes, msg_cena_loja, msg_comando,
                                 msg_deteccoes, msg_status_loja)


def test_deteccoes_ida_e_volta():
    det = pd.DataFrame({"cam_id": ["camera_0001", "camera_0002"], "pe_x": [10.04, 20.0], "pe_y": [5.0, 6.0],
                        "conf": [0.9, 0.5], "pe_cortado": [False, True]})
    sessao, ts, cams, d = ler_deteccoes(msg_deteccoes(7, 12.3456, ["camera_0001", "camera_0002"], det, 33.3))
    assert (sessao, ts, cams) == (7, 12.346, ["camera_0001", "camera_0002"])
    assert d.pe_cortado.tolist() == [False, True] and np.isclose(d.pe_x.iloc[0], 10.0)


def test_deteccoes_vazias():
    _, _, _, d = ler_deteccoes(msg_deteccoes(1, 1.0, [], pd.DataFrame(), 0))
    assert d.empty and list(d.columns) == ["cam_id", "pe_x", "pe_y", "conf", "pe_cortado"]


def test_cena_quatro_cameras_full_hd_cabe_no_limite():
    rng = np.random.default_rng(0)
    frames = {f"camera_000{i}": rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8) for i in range(4)}
    msg = msg_cena_loja(1, 0.0, [{"cam_id": c} for c in frames], frames)
    import json
    assert len(json.dumps(msg)) <= 250_000 * 2      # ruído puro é o pior caso para JPEG
    _, resol, reduzidos, _ = ler_cena_loja(msg)
    assert resol["camera_0000"] == (1920, 1080) and reduzidos["camera_0000"].shape[1] == 640


def test_comando_e_versao():
    assert ler_comando(msg_comando(False, 1.0)) is False
    with pytest.raises(ValueError):
        ler_comando({"v": 1, "ligada": True})
    with pytest.raises(ValueError):
        msg_status_loja(estado="dormindo")
    assert msg_status_loja(estado="pausada")["v"] == 2
