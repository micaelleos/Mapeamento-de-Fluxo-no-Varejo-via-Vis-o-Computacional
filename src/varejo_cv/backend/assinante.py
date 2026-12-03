"""Cliente MQTT do backend: assina as mensagens das lojas e publica os comandos (pausar/retomar)."""
from __future__ import annotations

import json
import logging
import threading

from ..mensagens import msg_comando
from ..servicos.ingestao import criar_assinante
from .estado import RegistroLojas

log = logging.getLogger(__name__)

TIPOS = ("deteccoes", "cena", "status", "conexao")


class AssinanteBackend:
    def __init__(self, cfg: dict, registro: RegistroLojas, intervalo_tick_s: float = 5.0):
        self.cfg, self.registro = cfg, registro
        self.mq = cfg["saida"]["mqtt"]
        self.base = self.mq["topico_base"]
        self.cliente = None
        self._conectado = threading.Event()
        self._parar = threading.Event()
        self._intervalo = intervalo_tick_s
        self._thread_tick: threading.Thread | None = None

    @property
    def conectado(self) -> bool:
        return self._conectado.is_set()

    def iniciar(self):
        self.cliente = criar_assinante(
            self.mq["host"], self.mq["porta"], self.mq.get("usuario"), self.mq.get("senha"), self.mq.get("tls"),
            self.cfg["backend"]["client_id"], [f"{self.base}/+/{t}" for t in TIPOS], self.rotear,
            ao_conectar=self._conectado.set, ao_desconectar=self._conectado.clear)
        self.cliente.loop_start()
        self._thread_tick = threading.Thread(target=self._laco_tick, daemon=True, name="backend-tick")
        self._thread_tick.start()

    def _laco_tick(self):
        while not self._parar.wait(self._intervalo):
            self.registro.tick()

    def rotear(self, topico: str, payload: bytes | str):
        """Entrega uma mensagem ao ``EstadoLoja`` da loja do tópico (também usado nos testes)."""
        partes = topico.split("/")
        if len(partes) < 3:
            return
        loja, tipo = partes[-2], partes[-1]
        if tipo not in TIPOS:
            return                                          # ex.: "instante" (legado v1)
        texto = payload.decode("utf-8", "replace") if isinstance(payload, (bytes, bytearray)) else payload
        try:
            estado = self.registro.obter(loja, criar=True)
            if tipo == "conexao":
                estado.receber_conexao(texto)
                return
            dados = json.loads(texto)
            {"deteccoes": estado.receber_deteccoes, "cena": estado.receber_cena,
             "status": estado.receber_status}[tipo](dados)
        except Exception:
            log.exception("Mensagem inválida em %s", topico)

    def publicar_comando(self, loja: str, ligada: bool, ts: float) -> bool:
        if not self.conectado or self.cliente is None:
            return False
        info = self.cliente.publish(f"{self.base}/{loja}/comando", json.dumps(msg_comando(ligada, ts)),
                                    qos=1, retain=True)
        info.wait_for_publish(timeout=5)
        return info.is_published()

    def parar(self):
        self._parar.set()
        if self.cliente is not None:
            self.cliente.loop_stop()
            self.cliente.disconnect()
        self.registro.fechar()
