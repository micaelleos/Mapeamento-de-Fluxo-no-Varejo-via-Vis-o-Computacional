import pytest

from varejo_cv.sintetico import gerar_cena


@pytest.fixture(scope="session")
def cena(tmp_path_factory):
    """Cena sintética pequena (960x540, 12 s, 6 pessoas), gerada uma vez por sessão de testes."""
    destino = tmp_path_factory.mktemp("cena")
    gerar_cena(destino, n_pessoas=6, duracao_s=12, largura=960, altura=540, h264=False)
    return destino


@pytest.fixture
def cfg_base(cena, tmp_path):
    return {
        "loja": "teste",
        "fonte": {"tipo": "arquivos", "diretorio": str(cena), "fps_amostragem": 2},
        "cameras": [{"cam_id": f"camera_{c:04d}", "canal": i + 1} for i, c in enumerate([644, 645, 646, 647])],
        "calibracao": {"formato": "nvidia", "arquivo": str(cena / "calibration_2025_format.json")},
        "planta": {"limites": [0, 20, 0, 12], "px_por_m": 10},
        "detector": {"tipo": "gt", "gt": {"arquivo": str(cena / "ground_truth.txt"), "ruido_px": 1.5,
                                          "taxa_falha": 0.0}},
        "saida": {"tipo": "jsonl", "jsonl": str(tmp_path / "saida.jsonl"), "status_cada_s": 1},
    }
