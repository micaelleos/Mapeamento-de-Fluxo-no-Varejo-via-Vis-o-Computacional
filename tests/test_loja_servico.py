import json

from varejo_cv.loja.servico import ServidorLoja
from varejo_cv.mensagens import msg_comando


def test_sessao_publica_cena_retida_e_deteccoes(mensagens_loja):
    cenas = [(t, p, r) for t, p, r in mensagens_loja.mensagens if t.endswith("/cena")]
    assert len(cenas) == 1 and cenas[0][2] is True
    assert cenas[0][0] == "varejo/teste/cena"
    dets = mensagens_loja.do_tipo("deteccoes")
    assert len(dets) == 24 and all(d["v"] == 2 for d in dets)
    assert len({d["sessao"] for d in dets}) == 1
    assert [d["ts"] for d in dets] == sorted(d["ts"] for d in dets)


def test_status_tem_campos_obrigatorios(cfg_loja, publicador_falso):
    s = ServidorLoja(cfg_loja, publicador_falso)
    s.rodar_sessao(max_instantes=4)
    st = s.mensagem_status()
    assert st["estado"] == "processando" and st["instantes"] == 4 and st["fps"] > 0
    assert set(st["cameras"]) == {"camera_0644", "camera_0645", "camera_0646", "camera_0647"}
    assert {"cpu_pct", "ram_pct", "gpu_pct"} <= set(st["recursos"])
    assert st["modelo"] == "gt-simulado" and st["dispositivo"] == "cpu"


def test_pausar_e_retomar_abre_sessao_nova(cfg_loja, publicador_falso):
    s = ServidorLoja(cfg_loja, publicador_falso)
    topico = "varejo/teste/comando"
    s.rodar_sessao(max_instantes=3)
    sessao1 = s.sessao
    publicador_falso.entregar(topico, json.dumps(msg_comando(False, 0)))
    assert s.ligada is False
    s.instantes = 0
    assert s.rodar_sessao(max_instantes=50) == "pausada"
    publicador_falso.entregar(topico, json.dumps(msg_comando(True, 0)))
    s.instantes = 0
    s.relogio = lambda: 2e9
    s.rodar_sessao(max_instantes=2)
    assert s.sessao != sessao1 and len(publicador_falso.do_tipo("cena")) == 2   # a pausada não chega a publicar


def test_inicia_pausada_com_comando_retido(cfg_loja, publicador_falso):
    s = ServidorLoja(cfg_loja, publicador_falso)
    publicador_falso.entregar("varejo/teste/comando", json.dumps(msg_comando(False, 0)))
    import threading
    th = threading.Thread(target=s.executar, kwargs={"espera_comando_s": 0.1})
    th.start()
    import time
    time.sleep(0.5)
    s.parar()
    th.join(5)
    assert publicador_falso.do_tipo("deteccoes") == []
    estados = [json.loads(p) if isinstance(p, str) else p for t, p, _ in publicador_falso.diretas
               if t.endswith("/status")]
    assert estados and estados[0]["estado"] == "pausada"
    assert ("varejo/teste/conexao", "offline", True) in publicador_falso.diretas
    assert publicador_falso.fechado


def test_erro_no_detector_vira_estado_erro(cfg_loja, publicador_falso):
    def quebrado(pacotes):
        raise RuntimeError("GPU sumiu")
    s = ServidorLoja(cfg_loja, publicador_falso, detector=quebrado)
    s.opc = dict(s.opc, espera_erro_s=0.05)
    import threading, time
    th = threading.Thread(target=s.executar, kwargs={"espera_comando_s": 0})
    th.start()
    time.sleep(1.0)
    s.parar()
    th.join(10)
    erros = [p for t, p, _ in publicador_falso.diretas if t.endswith("/status") and p["estado"] == "erro"]
    assert erros and "GPU sumiu" in erros[0]["erro"]
