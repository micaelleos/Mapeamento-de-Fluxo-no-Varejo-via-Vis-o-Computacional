"""Serviço da nuvem: assina os tópicos MQTT de todas as lojas e grava no banco.

    varejo-ingestao --db dados/varejo.sqlite --mqtt-host localhost
    varejo-ingestao --db dados/varejo.sqlite --jsonl dados/saida_loja.jsonl   # importa um arquivo
"""
from __future__ import annotations

import argparse
import json
import logging
import signal
import threading

from ..armazenamento import Banco

log = logging.getLogger("varejo.ingestao")


def importar_jsonl(banco: Banco, caminho) -> int:
    n = 0
    with open(caminho, encoding="utf-8") as f:
        for linha in f:
            if linha.strip():
                banco.registrar(json.loads(linha)["payload"])
                n += 1
    return n


def assinar_mqtt(banco: Banco, host, porta=1883, topico_base="varejo", usuario=None, senha=None,
                 parar: threading.Event | None = None):
    import paho.mqtt.client as mqtt
    parar = parar or threading.Event()
    contagem = {"n": 0}

    def ao_conectar(cliente, userdata, flags, codigo, props=None):
        cliente.subscribe(f"{topico_base}/+/+", qos=1)
        log.info("Assinando %s/+/+ em %s:%s", topico_base, host, porta)

    def ao_receber(cliente, userdata, msg):
        try:
            banco.registrar(json.loads(msg.payload))
            contagem["n"] += 1
            if contagem["n"] % 500 == 0:
                log.info("%d mensagens gravadas", contagem["n"])
        except Exception:
            log.exception("Mensagem inválida em %s", msg.topic)

    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="varejo-ingestao", clean_session=False)
    if usuario:
        cliente.username_pw_set(usuario, senha)
    cliente.on_connect, cliente.on_message = ao_conectar, ao_receber
    cliente.reconnect_delay_set(1, 30)
    cliente.connect_async(host, int(porta), keepalive=30)
    cliente.loop_start()
    parar.wait()
    cliente.loop_stop()
    cliente.disconnect()
    return contagem["n"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ingestão: MQTT → banco")
    ap.add_argument("--db", default="dados/varejo.sqlite")
    ap.add_argument("--mqtt-host", default="localhost")
    ap.add_argument("--mqtt-porta", type=int, default=1883)
    ap.add_argument("--topico-base", default="varejo")
    ap.add_argument("--usuario", default=None)
    ap.add_argument("--senha", default=None)
    ap.add_argument("--jsonl", default=None, help="importa um arquivo gerado com saida.tipo=jsonl e sai")
    ap.add_argument("--log", default="INFO")
    a = ap.parse_args(argv)
    logging.basicConfig(level=a.log, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    banco = Banco(a.db)
    if a.jsonl:
        log.info("%d mensagens importadas de %s", importar_jsonl(banco, a.jsonl), a.jsonl)
        return
    parar = threading.Event()
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda *_: parar.set())
    assinar_mqtt(banco, a.mqtt_host, a.mqtt_porta, a.topico_base, a.usuario, a.senha, parar)


if __name__ == "__main__":
    main()
