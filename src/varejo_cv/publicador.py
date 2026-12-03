"""Envio das mensagens para a nuvem.

``PublicadorMQTT`` grava toda mensagem primeiro numa caixa de saída SQLite local e só a apaga depois
da confirmação do broker (QoS 1). Se a internet da loja cair, nada se perde: as mensagens ficam no
disco e são reenviadas em ordem quando a conexão volta (*store and forward*).
"""
from __future__ import annotations

import json
import logging
import sqlite3
import ssl
import threading
import time
import uuid
from pathlib import Path

log = logging.getLogger(__name__)


class CaixaDeSaida:
    def __init__(self, caminho: str | Path):
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(str(caminho), check_same_thread=False, isolation_level=None)
        self._con.execute("PRAGMA journal_mode=WAL")
        self._con.execute("CREATE TABLE IF NOT EXISTS saida (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                          "topico TEXT, payload TEXT, retain INTEGER, criado REAL)")
        self._lock = threading.Lock()

    def adicionar(self, topico: str, payload: str, retain=False):
        with self._lock:
            self._con.execute("INSERT INTO saida (topico, payload, retain, criado) VALUES (?,?,?,?)",
                              (topico, payload, int(retain), time.time()))

    def pendentes(self, limite=200) -> list[tuple]:
        with self._lock:
            return self._con.execute("SELECT id, topico, payload, retain FROM saida ORDER BY id LIMIT ?",
                                     (limite,)).fetchall()

    def remover(self, ids):
        if not ids:
            return
        with self._lock:
            self._con.executemany("DELETE FROM saida WHERE id = ?", [(i,) for i in ids])

    def contar(self) -> int:
        with self._lock:
            return self._con.execute("SELECT COUNT(*) FROM saida").fetchone()[0]

    def fechar(self):
        with self._lock:
            self._con.close()


def _verdadeiro(v) -> bool:
    """Aceita bool ou texto vindo de variável de ambiente ("true", "1", "sim")."""
    return v if isinstance(v, bool) else str(v).strip().lower() in ("1", "true", "sim", "yes", "on")


class Publicador:
    def publicar(self, topico: str, payload: dict, retain=False): ...
    def pendentes(self) -> int: return 0
    def fechar(self, timeout_s=10.0): ...


class PublicadorJSONL(Publicador):
    """Escreve as mensagens num arquivo (uma por linha). Útil sem broker; importável pela ingestão."""

    def __init__(self, caminho):
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self._f = open(caminho, "a", encoding="utf-8")
        self._lock = threading.Lock()

    def publicar(self, topico, payload, retain=False):
        with self._lock:
            self._f.write(json.dumps({"topico": topico, "retain": retain, "payload": payload},
                                     ensure_ascii=False) + "\n")
            self._f.flush()

    def fechar(self, timeout_s=10.0):
        self._f.close()


class PublicadorMQTT(Publicador):
    def __init__(self, host="localhost", porta=1883, usuario=None, senha=None, tls=False,
                 client_id=None, buffer="dados/buffer.sqlite", lote=200,
                 ultima_vontade: tuple[str, str] | None = None,
                 online_ao_conectar: tuple[str, str] | None = None, **_):
        """``ultima_vontade`` = (tópico, texto) publicado retido pelo broker se a conexão cair sem aviso;
        ``online_ao_conectar`` = (tópico, texto) publicado retido a cada conexão."""
        import paho.mqtt.client as mqtt
        self.caixa = CaixaDeSaida(buffer)
        self.lote = lote
        self._assinaturas: dict[str, callable] = {}
        self._online = online_ao_conectar
        self._cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                    client_id=client_id or f"varejo-{uuid.uuid4().hex[:8]}")
        if usuario:
            self._cliente.username_pw_set(usuario, senha)
        if _verdadeiro(tls):
            self._cliente.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        if ultima_vontade:
            self._cliente.will_set(ultima_vontade[0], ultima_vontade[1], qos=1, retain=True)
        self._cliente.on_message = self._ao_receber
        self._cliente.reconnect_delay_set(1, 30)
        self._conectado = threading.Event()
        self._cliente.on_connect = self._ao_conectar
        self._cliente.on_disconnect = lambda *a, **k: self._conectado.clear()
        self._parar = threading.Event()
        self._cliente.connect_async(host, int(porta), keepalive=30)
        self._cliente.loop_start()
        self._thread = threading.Thread(target=self._enviar, daemon=True, name="mqtt-envio")
        self._thread.start()
        self.host, self.porta = host, porta

    def _ao_conectar(self, cliente, userdata, flags, codigo, props=None):
        if not codigo.is_failure:
            log.info("MQTT conectado a %s:%s", self.host, self.porta)
            for topico in self._assinaturas:
                cliente.subscribe(topico, qos=1)
            if self._online:
                cliente.publish(self._online[0], self._online[1], qos=1, retain=True)
            self._conectado.set()
        else:
            log.warning("MQTT recusou a conexão: %s", codigo)

    def publicar(self, topico, payload, retain=False):
        self.caixa.adicionar(topico, json.dumps(payload, ensure_ascii=False, separators=(",", ":")), retain)

    def publicar_direto(self, topico: str, payload, retain=False, qos=0) -> bool:
        """Sem caixa de saída (status, conexão): se estiver desconectado, a mensagem é descartada."""
        if not self._conectado.is_set():
            return False
        texto = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False,
                                                                    separators=(",", ":"))
        try:
            return self._cliente.publish(topico, texto, qos=qos, retain=retain).rc == 0
        except (RuntimeError, ValueError):
            return False

    def assinar(self, topico: str, callback):
        """``callback(topico, texto)``; reassinado automaticamente a cada reconexão."""
        self._assinaturas[topico] = callback
        if self._conectado.is_set():
            self._cliente.subscribe(topico, qos=1)

    def _ao_receber(self, cliente, userdata, msg):
        import paho.mqtt.client as mqtt
        for topico, cb in self._assinaturas.items():
            if mqtt.topic_matches_sub(topico, msg.topic):
                try:
                    cb(msg.topic, msg.payload.decode("utf-8", "replace"))
                except Exception:
                    log.exception("Erro ao tratar mensagem de %s", msg.topic)

    @property
    def conectado(self) -> bool:
        return self._conectado.is_set()

    def _enviar(self):
        while not self._parar.is_set():
            if not self._conectado.wait(timeout=1.0):
                continue
            linhas = self.caixa.pendentes(self.lote)
            if not linhas:
                self._parar.wait(0.05)
                continue
            enviados = []
            for id_, topico, payload, retain in linhas:
                try:
                    info = self._cliente.publish(topico, payload, qos=1, retain=bool(retain))
                    info.wait_for_publish(timeout=5)
                    if not info.is_published():
                        break
                except (RuntimeError, ValueError) as e:  # desconectou no meio
                    log.debug("Envio interrompido: %s", e)
                    break
                enviados.append(id_)
            self.caixa.remover(enviados)

    def pendentes(self) -> int:
        return self.caixa.contar()

    def fechar(self, timeout_s=10.0):
        """Espera esvaziar a caixa de saída (até ``timeout_s``) e desconecta."""
        limite = time.time() + timeout_s
        while self.caixa.contar() and time.time() < limite:
            time.sleep(0.1)
        self._parar.set()
        self._thread.join(timeout=2)
        self._cliente.loop_stop()
        self._cliente.disconnect()
        restantes = self.caixa.contar()
        if restantes:
            log.warning("%d mensagens ficaram no buffer local; serão enviadas na próxima execução", restantes)
        self.caixa.fechar()


def criar_publicador(cfg: dict) -> Publicador:
    s = cfg["saida"]
    if s["tipo"] == "jsonl":
        return PublicadorJSONL(s["jsonl"])
    if s["tipo"] == "mqtt":
        return PublicadorMQTT(buffer=s["buffer"], **s["mqtt"])
    raise ValueError(f"Saída desconhecida: {s['tipo']}")
