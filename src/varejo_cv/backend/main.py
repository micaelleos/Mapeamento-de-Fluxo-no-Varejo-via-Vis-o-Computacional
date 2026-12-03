"""Backend: assinante MQTT + API HTTP num só processo.

    varejo-backend --config configs/backend_local.yaml      # memória, sem auth (local)
    varejo-backend --config configs/backend_nuvem.yaml      # Firestore + Firebase Auth + EMQX
"""
from __future__ import annotations

import argparse
import logging
import os

from ..config import carregar_config
from .assinante import AssinanteBackend
from .estado import RegistroLojas
from .repositorio import criar_repositorio

log = logging.getLogger("varejo.backend")


def validar_config(cfg: dict):
    if cfg["auth"]["modo"] not in ("firebase", "desligado"):
        raise SystemExit(f"auth.modo inválido: {cfg['auth']['modo']}")
    if cfg["auth"]["modo"] == "desligado" and cfg["armazenamento"]["tipo"] != "memoria":
        raise SystemExit("auth.modo=desligado só é permitido com armazenamento.tipo=memoria "
                         "(dados reais exigem autenticação)")


def iniciar_firebase(cfg: dict):
    if cfg["armazenamento"]["tipo"] != "firestore" and cfg["auth"]["modo"] != "firebase":
        return
    import firebase_admin
    if firebase_admin._apps:
        return
    cred = None
    if cfg["armazenamento"].get("credenciais"):
        from firebase_admin import credentials
        cred = credentials.Certificate(cfg["armazenamento"]["credenciais"])
    opcoes = {"projectId": cfg["armazenamento"]["projeto"]} if cfg["armazenamento"].get("projeto") else None
    firebase_admin.initialize_app(cred, opcoes)


def montar(cfg: dict):
    from .api import criar_app
    validar_config(cfg)
    iniciar_firebase(cfg)
    registro = RegistroLojas(cfg, criar_repositorio(cfg))
    assinante = AssinanteBackend(cfg, registro)
    return criar_app(registro, assinante, cfg)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Backend: MQTT → planta → Firestore + API")
    ap.add_argument("--config", default=os.environ.get("CONFIG", "configs/backend_local.yaml"))
    ap.add_argument("--mqtt-host", default=None)
    ap.add_argument("--log", default="INFO")
    a = ap.parse_args(argv)
    logging.basicConfig(level=a.log, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    extra = {"saida": {"mqtt": {"host": a.mqtt_host}}} if a.mqtt_host else {}
    cfg = carregar_config(a.config, extra)
    app = montar(cfg)
    import uvicorn
    porta = int(os.environ.get("PORT", cfg["api"]["porta"]))       # Cloud Run define PORT
    uvicorn.run(app, host=cfg["api"]["host"], port=porta, log_level=a.log.lower())


if __name__ == "__main__":
    main()
