"""Persistência do backend: configuração da loja, histórico por minuto e último status.

Modelo em specs/001-backend-ingestao-loja/data-model.md:

- ``lojas/{loja}``: zonas, parâmetros, câmeras (ativa, calibração, resolução), simulação, limites,
  planta e ``status_loja``;
- ``lojas/{loja}/minutos/{AAAAMMDDhhmm}_{sessao}``: pontos e instantes de um minuto (arrays achatados).

``RepositorioMemoria`` serve aos testes e à execução local; ``RepositorioFirestore`` à nuvem.
"""
from __future__ import annotations

import copy
import logging
import threading
from typing import Callable, Protocol

log = logging.getLogger(__name__)

CallbackConfig = Callable[[dict], None]


class Repositorio(Protocol):
    def config(self, loja: str) -> dict: ...
    def salvar_config(self, loja: str, parcial: dict) -> None: ...
    def observar_config(self, loja: str, callback: CallbackConfig) -> None: ...
    def salvar_minuto(self, loja: str, doc: dict) -> None: ...
    def minutos(self, loja: str, t0: float, t1: float) -> list[dict]: ...
    def salvar_status(self, loja: str, resumo: dict) -> None: ...


def mesclar_config(atual: dict, parcial: dict) -> dict:
    """Merge raso por chave de primeiro nível; ``cameras`` e ``simulacao`` mesclam por item
    (igual ao ``set(merge=True)`` do Firestore para esses campos). ``zonas`` é substituída inteira."""
    novo = copy.deepcopy(atual)
    for k, v in parcial.items():
        if k == "cameras" and isinstance(v, dict):
            cams = novo.setdefault("cameras", {})
            for cam, dados in v.items():
                cams[cam] = {**cams.get(cam, {}), **(dados or {})}
        elif k in ("simulacao", "parametros", "status_loja") and isinstance(v, dict) \
                and isinstance(novo.get(k), dict):
            novo[k] = {**novo[k], **v}
        else:
            novo[k] = copy.deepcopy(v)
    return novo


class RepositorioMemoria:
    def __init__(self):
        self._lojas: dict[str, dict] = {}
        self._minutos: dict[str, dict[str, dict]] = {}
        self._observadores: dict[str, list[CallbackConfig]] = {}
        self._lock = threading.RLock()

    def config(self, loja: str) -> dict:
        with self._lock:
            return copy.deepcopy(self._lojas.get(loja, {}))

    def salvar_config(self, loja: str, parcial: dict) -> None:
        with self._lock:
            self._lojas[loja] = mesclar_config(self._lojas.get(loja, {}), parcial)
            atual, obs = copy.deepcopy(self._lojas[loja]), list(self._observadores.get(loja, []))
        for cb in obs:
            cb(copy.deepcopy(atual))

    def observar_config(self, loja: str, callback: CallbackConfig) -> None:
        with self._lock:
            self._observadores.setdefault(loja, []).append(callback)

    def salvar_minuto(self, loja: str, doc: dict) -> None:
        with self._lock:
            self._minutos.setdefault(loja, {})[doc["id"]] = copy.deepcopy(doc)

    def minutos(self, loja: str, t0: float, t1: float) -> list[dict]:
        with self._lock:
            docs = [d for d in self._minutos.get(loja, {}).values() if t0 - 60 <= d["inicio_ts"] <= t1]
        return sorted(copy.deepcopy(docs), key=lambda d: (d["inicio_ts"], d["id"]))

    def salvar_status(self, loja: str, resumo: dict) -> None:
        with self._lock:   # não notifica observadores: status não é configuração
            self._lojas[loja] = mesclar_config(self._lojas.get(loja, {}), {"status_loja": resumo})


class RepositorioFirestore:
    def __init__(self, cliente=None, projeto: str | None = None):
        if cliente is None:
            from firebase_admin import firestore
            cliente = firestore.client()
        self.db = cliente

    def _doc(self, loja: str):
        return self.db.collection("lojas").document(loja)

    def config(self, loja: str) -> dict:
        snap = self._doc(loja).get()
        return (snap.to_dict() or {}) if snap.exists else {}

    def salvar_config(self, loja: str, parcial: dict) -> None:
        resto = {k: v for k, v in parcial.items() if k != "zonas"}
        if resto:
            self._doc(loja).set(resto, merge=True)
        if "zonas" in parcial:            # substitui o mapa inteiro (merge=True manteria zonas removidas)
            self._doc(loja).set({"zonas": parcial["zonas"]}, merge=["zonas"])

    def observar_config(self, loja: str, callback: CallbackConfig) -> None:
        def _ao_mudar(docs, _mudancas, _ts):
            for d in docs:
                try:
                    callback(d.to_dict() or {})
                except Exception:
                    log.exception("Erro ao aplicar a configuração da loja %s", loja)
        self._watch = self._doc(loja).on_snapshot(_ao_mudar)

    def salvar_minuto(self, loja: str, doc: dict) -> None:
        dados = {k: v for k, v in doc.items() if k != "id"}
        self._doc(loja).collection("minutos").document(doc["id"]).set(dados)

    def minutos(self, loja: str, t0: float, t1: float) -> list[dict]:
        from google.cloud.firestore_v1.base_query import FieldFilter
        q = (self._doc(loja).collection("minutos")
             .where(filter=FieldFilter("inicio_ts", ">=", t0 - 60))
             .where(filter=FieldFilter("inicio_ts", "<=", t1)))
        docs = [{"id": s.id, **s.to_dict()} for s in q.stream()]
        return sorted(docs, key=lambda d: (d["inicio_ts"], d["id"]))

    def salvar_status(self, loja: str, resumo: dict) -> None:
        self._doc(loja).set({"status_loja": resumo}, merge=True)


def criar_repositorio(cfg: dict) -> Repositorio:
    a = cfg["armazenamento"]
    if a["tipo"] == "memoria":
        return RepositorioMemoria()
    if a["tipo"] == "firestore":
        return RepositorioFirestore(projeto=a.get("projeto"))
    raise ValueError(f"Armazenamento desconhecido: {a['tipo']}")
