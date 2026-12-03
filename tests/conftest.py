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


# ---------------------------------------------------------------- contrato v2 (loja → backend)
def carregar_cfg(dados: dict, tmp_path, nome="cfg.yaml") -> dict:
    import yaml
    from varejo_cv.config import carregar_config
    p = tmp_path / nome
    p.write_text(yaml.safe_dump(dados))
    return carregar_config(p)


class PublicadorFalso:
    """Guarda as mensagens em memória; entrega comandos de forma síncrona com ``entregar``."""

    def __init__(self):
        self.mensagens: list[tuple[str, object, bool]] = []
        self.diretas: list[tuple[str, object, bool]] = []
        self.assinaturas: dict = {}
        self.fechado = False

    def publicar(self, topico, payload, retain=False):
        self.mensagens.append((topico, payload, retain))

    def publicar_direto(self, topico, payload, retain=False, qos=0):
        self.diretas.append((topico, payload, retain))
        return True

    def assinar(self, topico, callback):
        self.assinaturas[topico] = callback

    def entregar(self, topico, texto):
        self.assinaturas[topico](topico, texto)

    def pendentes(self):
        return 0

    def fechar(self, timeout_s=10.0):
        self.fechado = True

    def do_tipo(self, tipo):
        return [p for t, p, _ in self.mensagens if t.endswith("/" + tipo)]


@pytest.fixture
def publicador_falso():
    return PublicadorFalso()


@pytest.fixture
def cfg_loja(cfg_base, tmp_path):
    return carregar_cfg(cfg_base, tmp_path, "loja.yaml")


@pytest.fixture
def mensagens_loja(cfg_loja):
    """Uma sessão completa da cena sintética, publicada pelo ServidorLoja (DetectorGT)."""
    from varejo_cv.loja.servico import ServidorLoja
    pub = PublicadorFalso()
    s = ServidorLoja(cfg_loja, pub)
    assert s.rodar_sessao() == "fim"
    return pub


@pytest.fixture
def cfg_backend(cfg_base, tmp_path):
    dados = {k: v for k, v in cfg_base.items() if k not in ("fonte", "detector", "saida", "cameras")}
    dados.update({"armazenamento": {"tipo": "memoria"}, "auth": {"modo": "desligado"},
                  "zonas": {"A": [0, 10, 0, 12], "B": [10, 20, 0, 12]}})
    return carregar_cfg(dados, tmp_path, "backend.yaml")
