import numpy as np

from varejo_cv.deteccao import criar_detector
from varejo_cv.fontes import FonteArquivos
from varejo_cv.mensagens import ler_cena_loja, msg_cena_loja
from varejo_cv.pipeline import Processador

from conftest import carregar_cfg


def test_processar_igual_a_detectar_mais_processar_deteccoes(cfg_base, cena, tmp_path):
    cfg = carregar_cfg(cfg_base, tmp_path)
    inteiro = Processador(cfg)
    dividido = Processador(cfg, sem_detector=True)
    detector = criar_detector(cfg)
    videos = {c["cam_id"]: cena / c["cam_id"] / "video.mp4" for c in cfg["cameras"]}
    for k, inst in enumerate(FonteArquivos(videos, 2, duracao_s=6)):
        if k == 0:
            dividido.preparar(inst)
        a = inteiro.processar(inst)
        b = dividido.processar_deteccoes(inst.ts, detector(inst.pacotes),
                                         [p.cam_id for p in inst.pacotes])
        assert len(a.pessoas) == len(b.pessoas)
        assert sorted(a.pessoas.track_id) == sorted(b.pessoas.track_id)


def test_preparar_cena_com_jpeg_reduzido(cfg_base, cena, tmp_path):
    cfg = carregar_cfg(cfg_base, tmp_path)
    videos = {c["cam_id"]: cena / c["cam_id"] / "video.mp4" for c in cfg["cameras"]}
    inst = next(iter(FonteArquivos(videos, 2, duracao_s=1)))
    frames = {p.cam_id: p.frame for p in inst.pacotes}
    msg = msg_cena_loja(1, inst.ts, cfg["cameras"], frames, lado_max=320, qualidade=60)
    _, resol, reduzidos, _ = ler_cena_loja(msg)
    assert resol["camera_0644"] == (960, 540) and max(reduzidos["camera_0644"].shape[:2]) == 320
    p1, p2 = Processador(cfg, sem_detector=True), Processador(cfg, sem_detector=True)
    r1 = p1.preparar_cena(resol, frames)
    r2 = p2.preparar_cena(resol, reduzidos)
    assert r1["planta"].shape == r2["planta"].shape
    assert np.allclose(p1.calibs["camera_0644"].H_img2piso, p2.calibs["camera_0644"].H_img2piso)


def test_camera_sem_calibracao_nao_quebra_no_modo_dividido(cfg_base, tmp_path):
    cfg = carregar_cfg(dict(cfg_base, cameras=cfg_base["cameras"] + [{"cam_id": "camera_9999"}]), tmp_path)
    p = Processador(cfg, sem_detector=True)
    assert p.cameras_sem_calibracao == ["camera_9999"]
