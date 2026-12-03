import json

import numpy as np

from varejo_cv.backend.estado import EstadoLoja, RegistroLojas
from varejo_cv.backend.repositorio import RepositorioMemoria
from varejo_cv.ground_truth import carregar_ground_truth, gt_no_mundo
from varejo_cv.mensagens import msg_status_loja


class Relogio:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def _estado(cfg_backend, repo=None, relogio=None):
    return EstadoLoja("teste", cfg_backend, repo or RepositorioMemoria(), relogio or Relogio())


def _alimentar(estado, pub, n=None):
    estado.receber_cena(pub.do_tipo("cena")[0])
    for p in pub.do_tipo("deteccoes")[:n]:
        estado.receber_deteccoes(p)


def test_pessoas_aparecem_no_ao_vivo_com_ids_estaveis(cfg_backend, mensagens_loja):
    e = _estado(cfg_backend)
    _alimentar(e, mensagens_loja, 6)
    av = e.ao_vivo_api()
    assert av["pessoas"] and av["limites"] == [0, 20, 0, 12]
    ids_antes = {p["id"] for p in av["pessoas"]}
    e.receber_deteccoes(mensagens_loja.do_tipo("deteccoes")[6])
    assert ids_antes & {p["id"] for p in e.ao_vivo_api()["pessoas"]}
    assert any(len(t) > 1 for t in e.ao_vivo_api()["trilhas"].values())


def test_contagem_proxima_do_gabarito_sem_dupla_contagem(cfg_backend, mensagens_loja, cena):
    e = _estado(cfg_backend)
    e.receber_cena(mensagens_loja.do_tipo("cena")[0])
    gt = gt_no_mundo(carregar_ground_truth(cena / "ground_truth.txt"))
    por_frame = gt.groupby("frame_idx").obj_id.nunique()
    acertos, total = 0, 0
    deteccoes = mensagens_loja.do_tipo("deteccoes")
    t0 = deteccoes[0]["ts"]
    for p in deteccoes:
        e.receber_deteccoes(p)
        frame = int(round((p["ts"] - t0) * 30))           # vídeo de 30 fps, ts0 = primeiro frame
        esperado = por_frame.get(frame, 0)
        total += 1
        acertos += abs(len(e.ao_vivo_api()["pessoas"]) - esperado) <= max(1, 0.1 * esperado)
    assert acertos / total >= 0.9


def test_duplicata_e_ts_antigo_sao_descartados(cfg_backend, mensagens_loja):
    e = _estado(cfg_backend)
    _alimentar(e, mensagens_loja, 5)
    n_inst = len(e.buffer["instantes"])
    e.receber_deteccoes(mensagens_loja.do_tipo("deteccoes")[4])      # repetida
    e.receber_deteccoes(mensagens_loja.do_tipo("deteccoes")[1])      # antiga
    assert len(e.buffer["instantes"]) == n_inst


def test_deteccoes_antes_da_cena_sao_processadas_depois(cfg_backend, mensagens_loja):
    e = _estado(cfg_backend)
    for p in mensagens_loja.do_tipo("deteccoes")[:3]:
        e.receber_deteccoes(p)
    assert e.ao_vivo_api()["pessoas"] == []
    e.receber_cena(mensagens_loja.do_tipo("cena")[0])
    assert len(e.buffer["instantes"]) == 3 * 3


def test_sessao_nova_zera_rastreamento_e_grava_minuto(cfg_backend, mensagens_loja):
    repo = RepositorioMemoria()
    e = _estado(cfg_backend, repo)
    _alimentar(e, mensagens_loja, 4)
    cena = dict(mensagens_loja.do_tipo("cena")[0], sessao=mensagens_loja.do_tipo("cena")[0]["sessao"] + 1)
    e.receber_cena(cena)
    assert e.ao_vivo_api()["pessoas"] == [] and e.ultimo_ts is None
    assert repo.minutos("teste", 0, 1e12)                    # buffer da sessão anterior gravado


def test_camera_inativa_e_ignorada(cfg_backend, mensagens_loja):
    repo = RepositorioMemoria()
    e = _estado(cfg_backend, repo)
    e.receber_cena(mensagens_loja.do_tipo("cena")[0])
    repo.salvar_config("teste", {"cameras": {c: {"ativa": False} for c in
                                             ["camera_0644", "camera_0645", "camera_0646", "camera_0647"]}})
    for p in mensagens_loja.do_tipo("deteccoes")[:5]:
        e.receber_deteccoes(p)
    assert e.ao_vivo_api()["pessoas"] == []


def test_documento_de_minuto(cfg_backend, mensagens_loja):
    repo = RepositorioMemoria()
    e = _estado(cfg_backend, repo)
    _alimentar(e, mensagens_loja)
    e.fechar()
    docs = repo.minutos("teste", 0, 1e12)
    assert docs and all(len(d["pontos"]) % 4 == 0 and len(d["instantes"]) % 3 == 0 for d in docs)
    assert all(d["inicio_ts"] % 60 == 0 for d in docs)
    assert sum(len(d["instantes"]) // 3 for d in docs) == len(mensagens_loja.do_tipo("deteccoes"))
    assert repo.config("teste")["planta_jpg_b64"]


def _status(estado="processando", **extra):
    return msg_status_loja(estado=estado, sessao=1, fps=4.0, lat_ms_p95=50.0,
                           recursos={"cpu_pct": 10.0, "ram_pct": 20.0, "gpu_pct": None}, **extra)


def test_status_online_offline_e_historico(cfg_backend):
    rel = Relogio()
    repo = RepositorioMemoria()
    e = _estado(cfg_backend, repo, rel)
    assert e.status_api()["online"] is False
    e.receber_conexao("online")
    e.receber_status(_status())
    assert e.status_api()["online"] and e.status_api()["atual"]["estado"] == "processando"
    rel.t += 16
    assert e.status_api()["online"] is False                     # timeout de 15 s
    e.receber_status(_status())
    e.receber_conexao("offline")                                 # Last Will
    assert e.status_api()["online"] is False
    for _ in range(200):
        rel.t += 5
        e.receber_status(_status())
    assert len(e.status_api()["historico"]) == 180
    assert repo.config("teste")["status_loja"]["estado"] == "processando"
    e2 = _estado(cfg_backend, repo, rel)                         # "reinício" do backend
    assert e2.status_api()["atual"]["estado"] == "processando"


def test_status_pausada(cfg_backend):
    e = _estado(cfg_backend)
    e.receber_status(_status("pausada"))
    assert e.status_api()["online"] and e.status_api()["atual"]["estado"] == "pausada"


def test_registro_cria_loja_sob_demanda(cfg_backend):
    r = RegistroLojas(cfg_backend, RepositorioMemoria())
    assert r.obter("teste") is not None and r.obter("outra") is None
    assert r.obter("outra", criar=True).loja == "outra"


def test_loja_sem_calibracao_espera_upload(cfg_backend, mensagens_loja, cena):
    from varejo_cv.calibracao import carregar_calibracao_nvidia
    e = EstadoLoja("outra", cfg_backend, RepositorioMemoria(), Relogio(), calibs_config={})
    e.receber_cena(mensagens_loja.do_tipo("cena")[0])
    for p in mensagens_loja.do_tipo("deteccoes")[:3]:
        e.receber_deteccoes(p)
    assert e.proc is None and e.ao_vivo_api()["pessoas"] == []
    calibs = carregar_calibracao_nvidia(cena / "calibration_2025_format.json")
    for c in ["camera_0644", "camera_0645", "camera_0646", "camera_0647"]:
        e.aplicar_calibracao(c, calibs[c])
    assert e.proc is not None
    for p in mensagens_loja.do_tipo("deteccoes")[3:6]:
        e.receber_deteccoes(p)
    assert e.ao_vivo_api()["pessoas"]


def test_firestore_substitui_zonas_inteiras():
    from varejo_cv.backend.repositorio import RepositorioFirestore

    class Doc:
        def __init__(self):
            self.chamadas = []

        def set(self, dados, merge=False):
            self.chamadas.append((dados, merge))

    doc = Doc()
    repo = RepositorioFirestore(cliente=object())
    repo._doc = lambda loja: doc
    repo.salvar_config("x", {"zonas": {"A": [0, 1, 0, 1]}, "parametros": {"sigma_m": 1.0}})
    assert ({"parametros": {"sigma_m": 1.0}}, True) in doc.chamadas
    assert ({"zonas": {"A": [0, 1, 0, 1]}}, ["zonas"]) in doc.chamadas
