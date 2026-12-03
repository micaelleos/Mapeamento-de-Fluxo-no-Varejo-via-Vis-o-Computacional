import json

import pytest
from fastapi.testclient import TestClient

from varejo_cv.backend.api import criar_app
from varejo_cv.backend.assinante import AssinanteBackend
from varejo_cv.backend.estado import RegistroLojas
from varejo_cv.backend.repositorio import RepositorioMemoria

from conftest import carregar_cfg


class AssinanteFalso:
    def __init__(self, conectado=True):
        self.conectado = conectado
        self.comandos = []

    def publicar_comando(self, loja, ligada, ts):
        if not self.conectado:
            return False
        self.comandos.append((loja, ligada))
        return True


@pytest.fixture
def ambiente(cfg_backend):
    repo = RepositorioMemoria()
    registro = RegistroLojas(cfg_backend, repo)
    assinante = AssinanteFalso()
    app = criar_app(registro, assinante, cfg_backend, iniciar_assinante=False)
    return TestClient(app), registro, repo, assinante, cfg_backend


def _injetar(registro, cfg, mensagens_loja, n=None):
    roteador = AssinanteBackend(cfg, registro)                 # só o roteamento, sem conectar
    roteador.rotear("varejo/teste/cena", json.dumps(mensagens_loja.do_tipo("cena")[0]))
    for p in mensagens_loja.do_tipo("deteccoes")[:n]:
        roteador.rotear("varejo/teste/deteccoes", json.dumps(p).encode())
    roteador.rotear("varejo/teste/instante", b"{}")           # legado: ignorado


def test_health_e_loja_desconhecida(ambiente):
    c, *_ = ambiente
    assert c.get("/health").json()["ok"] is True
    assert c.get("/api/lojas/nao_existe/ao-vivo").status_code == 404
    assert c.get("/api/lojas").json()["lojas"] == ["teste"]


def test_ao_vivo_antes_e_depois(ambiente, mensagens_loja):
    c, registro, _, _, cfg = ambiente
    r = c.get("/api/lojas/teste/ao-vivo").json()
    assert r["pessoas"] == [] and r["ts"] is None
    _injetar(registro, cfg, mensagens_loja, 6)
    r = c.get("/api/lojas/teste/ao-vivo").json()
    assert r["pessoas"] and r["limites"] == [0, 20, 0, 12] and r["trilhas"]


def test_auth_firebase_exige_token(cfg_backend, tmp_path):
    cfg = dict(cfg_backend, auth={"modo": "firebase"})
    app = criar_app(RegistroLojas(cfg, RepositorioMemoria()), AssinanteFalso(), cfg, iniciar_assinante=False)
    app.state.verificar_token = lambda t: {"uid": "u1"} if t == "bom" else (_ for _ in ()).throw(ValueError())
    c = TestClient(app)
    assert c.get("/api/lojas/teste/status").status_code == 401
    assert c.get("/api/lojas/teste/status", headers={"Authorization": "Bearer ruim"}).status_code == 401
    assert c.get("/api/lojas/teste/status", headers={"Authorization": "Bearer bom"}).status_code == 200
    assert c.get("/health").status_code == 200


def test_status(ambiente):
    c, registro, *_ = ambiente
    from varejo_cv.mensagens import msg_status_loja
    registro.obter("teste").receber_status(msg_status_loja(estado="processando", fps=5.0))
    r = c.get("/api/lojas/teste/status").json()
    assert r["online"] is True and r["atual"]["estado"] == "processando" and len(r["historico"]) == 1


def test_analise(ambiente, mensagens_loja, monkeypatch):
    c, registro, _, _, cfg = ambiente
    _injetar(registro, cfg, mensagens_loja)
    ate = mensagens_loja.do_tipo("deteccoes")[-1]["ts"] + 1
    r = c.get(f"/api/lojas/teste/analise?minutos=15&ate={ate}")
    assert r.status_code == 200
    j = r.json()
    assert j["kpis"]["visitantes_unicos"] == 6 and {z["zona"] for z in j["por_zona"]} == {"A", "B"}
    assert j["heatmap"]["grade"] and j["config_versao"]
    assert c.get("/api/lojas/teste/analise?minutos=7").status_code == 422
    e = registro.obter("teste")
    chamadas = []
    import varejo_cv.backend.api as api_mod
    original = api_mod.analisar
    monkeypatch.setattr(api_mod, "analisar", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    c.get(f"/api/lojas/teste/analise?minutos=15&ate={ate}")
    assert chamadas == []                                    # veio do cache
    assert e.cache


def test_simulacao(ambiente):
    c, _, repo, assinante, _ = ambiente
    r = c.post("/api/lojas/teste/simulacao", json={"ligada": False})
    assert r.status_code == 200 and assinante.comandos == [("teste", False)]
    assert repo.config("teste")["simulacao"]["ligada"] is False
    assinante.conectado = False
    assert c.post("/api/lojas/teste/simulacao", json={"ligada": True}).status_code == 503
    assert repo.config("teste")["simulacao"]["ligada"] is False


def test_calibracao_upload(ambiente, mensagens_loja, cena):
    c, registro, repo, _, cfg = ambiente
    _injetar(registro, cfg, mensagens_loja, 3)
    arq = (cena / "calibration_2025_format.json").read_bytes()
    r = c.post("/api/lojas/teste/cameras/camera_0644/calibracao", files={"arquivo": ("c.json", arq)})
    assert r.status_code == 200 and r.json()["aplicada"] is True and r.json()["formato_origem"] == "nvidia"
    assert len(repo.config("teste")["cameras"]["camera_0644"]["calibracao"]["H_img2piso"]) == 9
    r = c.post("/api/lojas/teste/cameras/camera_0644/calibracao", files={"arquivo": ("c.json", b"{nao json")})
    assert r.status_code == 422 and "JSON" in r.json()["detail"]
    r = c.post("/api/lojas/teste/cameras/camera_0644/calibracao",
               files={"arquivo": ("c.json", json.dumps({"H_img2piso": [[1, 0], [0, 1]]}).encode())})
    assert r.status_code == 422
    _injetar(registro, cfg, mensagens_loja)                   # continua processando
    assert c.get("/api/lojas/teste/ao-vivo").json()["pessoas"]


def test_config_ler_e_editar(ambiente, mensagens_loja):
    c, registro, repo, _, cfg = ambiente
    _injetar(registro, cfg, mensagens_loja, 3)
    r = c.get("/api/lojas/teste/config").json()
    assert set(r["zonas"]) == {"A", "B"} and r["parametros"]["vel_parado_m_s"] > 0
    cams = {x["cam_id"]: x for x in r["cameras"]}
    assert cams["camera_0644"]["calibrada"] and cams["camera_0644"]["na_cena"] and cams["camera_0644"]["ativa"]
    assert r["faixas"]["fusao_dist_m"] == {"min": 0.2, "max": 3.0}
    v0 = r["versao"]
    r = c.put("/api/lojas/teste/config", json={"zonas": {"Tudo": [0, 20, 0, 12]},
                                               "parametros": {"vel_parado_m_s": 0.4},
                                               "cameras": {"camera_0645": {"ativa": False}}})
    assert r.status_code == 200
    j = r.json()
    assert j["zonas"] == {"Tudo": [0, 20, 0, 12]} and j["zonas_personalizadas"] and j["versao"] != v0
    assert j["parametros"]["vel_parado_m_s"] == 0.4
    assert not {x["cam_id"]: x for x in j["cameras"]}["camera_0645"]["ativa"]
    assert c.put("/api/lojas/teste/config", json={"parametros": {"vel_parado_m_s": 50}}).status_code == 422
    assert c.put("/api/lojas/teste/config", json={"zonas": {"X": [5, 1, 0, 1]}}).status_code == 422
    j = c.put("/api/lojas/teste/config", json={"restaurar_zonas": True}).json()
    assert set(j["zonas"]) == {"A", "B"} and not j["zonas_personalizadas"]


def test_imagens(ambiente, mensagens_loja):
    c, registro, _, _, cfg = ambiente
    assert c.get("/api/lojas/teste/imagens").json()["planta_jpg_b64"] is None
    _injetar(registro, cfg, mensagens_loja, 2)
    j = c.get("/api/lojas/teste/imagens").json()
    assert j["planta_jpg_b64"] and len(j["cameras"]) == 4 and j["limites"] == [0, 20, 0, 12]


def test_lista_de_emails_permitidos(cfg_backend):
    from varejo_cv.backend.api import email_permitido, lista_permitidos
    assert lista_permitidos(" A@x.com, @empresa.com ,") == ["a@x.com", "@empresa.com"]
    assert email_permitido("qualquer@y.com", [])
    assert email_permitido("a@x.com", ["a@x.com"]) and email_permitido("b@empresa.com", ["@empresa.com"])
    assert not email_permitido("b@outra.com", ["a@x.com", "@empresa.com"]) and not email_permitido(None, ["a@x.com"])
    cfg = dict(cfg_backend, auth={"modo": "firebase", "permitidos": "dona@loja.com"})
    app = criar_app(RegistroLojas(cfg, RepositorioMemoria()), AssinanteFalso(), cfg, iniciar_assinante=False)
    app.state.verificar_token = lambda t: {"uid": t, "email": f"{t}@loja.com", "email_verified": True}
    c = TestClient(app)
    assert c.get("/api/lojas", headers={"Authorization": "Bearer dona"}).status_code == 200
    r = c.get("/api/lojas", headers={"Authorization": "Bearer intrusa"})
    assert r.status_code == 403 and "não tem acesso" in r.json()["detail"]
