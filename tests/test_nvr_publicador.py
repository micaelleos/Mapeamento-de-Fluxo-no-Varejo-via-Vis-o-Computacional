import json
import os
from datetime import datetime, timedelta, timezone

from varejo_cv.config import carregar_config
from varejo_cv.fontes.nvr import NVRGenerico, criar_nvr
from varejo_cv.publicador import CaixaDeSaida, PublicadorJSONL


def test_urls_hikvision():
    nvr = criar_nvr({"marca": "hikvision", "host": "10.0.0.5", "usuario": "admin", "senha": "s@nha#1"})
    assert nvr.url_ao_vivo(3, substream=False) == "rtsp://admin:s%40nha%231@10.0.0.5:554/Streaming/Channels/301"
    assert nvr.url_ao_vivo(12).endswith("/Streaming/Channels/1202")
    ini = datetime(2026, 12, 1, 10, 0, tzinfo=timezone(timedelta(hours=-3)))
    url = nvr.url_gravacao(1, ini, ini + timedelta(hours=1))
    assert "Streaming/tracks/102?starttime=20261201T130000Z&endtime=20261201T140000Z" in url


def test_urls_intelbras():
    nvr = criar_nvr({"marca": "intelbras", "host": "nvr.loja", "porta_rtsp": 554})
    assert nvr.url_ao_vivo(2) == "rtsp://nvr.loja:554/cam/realmonitor?channel=2&subtype=1"
    url = nvr.url_gravacao(2, datetime(2026, 12, 1, 9), datetime(2026, 12, 1, 21), substream=False)
    assert url.endswith("cam/playback?channel=2&subtype=0&starttime=2026_12_01_09_00_00&endtime=2026_12_01_21_00_00")


def test_nvr_generico():
    nvr = NVRGenerico("mediamtx", porta_rtsp=8554, modelo_url="rtsp://{host}:{porta}/loja/cam{canal}")
    assert nvr.url_ao_vivo(4) == "rtsp://mediamtx:8554/loja/cam4"


def test_caixa_de_saida_preserva_ordem(tmp_path):
    caixa = CaixaDeSaida(tmp_path / "b.sqlite")
    for i in range(5):
        caixa.adicionar("t", json.dumps({"i": i}))
    linhas = caixa.pendentes(3)
    assert [json.loads(l[2])["i"] for l in linhas] == [0, 1, 2]
    caixa.remover([l[0] for l in linhas])
    assert caixa.contar() == 2
    caixa.fechar()
    assert CaixaDeSaida(tmp_path / "b.sqlite").contar() == 2   # sobrevive a reinício


def test_config_expande_variaveis(tmp_path):
    os.environ["NVR_SENHA_TESTE"] = "segredo"
    p = tmp_path / "c.yaml"
    p.write_text("loja: x\nfonte: {nvr: {senha: '${NVR_SENHA_TESTE}', host: '${HOST_QUE_NAO_EXISTE:-padrao}'}}\n"
                 "cameras: [{cam_id: Camera_12}]\n")
    cfg = carregar_config(p)
    assert cfg["fonte"]["nvr"]["senha"] == "segredo" and cfg["fonte"]["nvr"]["host"] == "padrao"
    assert cfg["cameras"][0]["cam_id"] == "camera_0012" and cfg["fusao"]["dist_m"] == 1.0
    assert cfg["saida"]["buffer"].endswith("buffer_x.sqlite")


def test_publicador_jsonl(tmp_path):
    pub = PublicadorJSONL(tmp_path / "s.jsonl")
    pub.publicar("varejo/a/instante", {"tipo": "instante"})
    pub.fechar()
    assert json.loads((tmp_path / "s.jsonl").read_text())["topico"] == "varejo/a/instante"
