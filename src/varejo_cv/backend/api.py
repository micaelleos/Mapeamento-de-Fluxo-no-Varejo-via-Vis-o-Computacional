"""API HTTP do backend (contrato em specs/001-backend-ingestao-loja/contracts/api.md).

Rotas ``/api/*`` exigem ``Authorization: Bearer <Firebase ID token>`` (``auth.modo: firebase``).
``auth.modo: desligado`` só é aceito com armazenamento em memória (execução local e testes).
"""
from __future__ import annotations

import json
import logging
import threading
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .. import __version__
from ..calibracao import calib_de_upload
from .analise import PERIODOS_MIN, analisar
from .estado import EstadoLoja, RegistroLojas

log = logging.getLogger(__name__)
TAMANHO_MAX_CALIBRACAO = 2 * 1024 * 1024


class CorpoSimulacao(BaseModel):
    ligada: bool


class CorpoConfig(BaseModel):
    zonas: dict | None = None
    restaurar_zonas: bool = False
    parametros: dict | None = None
    cameras: dict | None = None


def _verificar_token_firebase(token: str) -> dict:
    from firebase_admin import auth
    return auth.verify_id_token(token)


def lista_permitidos(valor) -> list[str]:
    if not valor:
        return []
    itens = valor.split(",") if isinstance(valor, str) else valor
    return [str(i).strip().lower() for i in itens if str(i).strip()]


def email_permitido(email: str | None, permitidos: list[str]) -> bool:
    """Vazio = qualquer usuário autenticado. Itens: e-mail exato ou "@dominio"."""
    if not permitidos:
        return True
    email = (email or "").lower()
    return any(email == p or (p.startswith("@") and email.endswith(p)) for p in permitidos)


def criar_app(registro: RegistroLojas, assinante, cfg: dict, iniciar_assinante: bool = True) -> FastAPI:
    @asynccontextmanager
    async def ciclo(app: FastAPI):
        if iniciar_assinante:
            assinante.iniciar()
        yield
        if iniciar_assinante:
            assinante.parar()

    app = FastAPI(title="Varejo CV · backend", version=__version__, lifespan=ciclo)
    app.state.verificar_token = _verificar_token_firebase
    app.state.relogio = time.time
    cache_lock = threading.Lock()
    permitidos = lista_permitidos(cfg["auth"].get("permitidos"))
    if cfg["auth"]["modo"] == "firebase" and not permitidos:
        log.warning("auth.permitidos vazio: qualquer conta do Firebase Auth do projeto acessa a API")
    if cfg["api"].get("cors_origens"):
        origens = cfg["api"]["cors_origens"]
        if isinstance(origens, str):
            origens = [o.strip() for o in origens.split(",") if o.strip()]
        app.add_middleware(CORSMiddleware, allow_origins=origens, allow_methods=["*"],
                           allow_headers=["Authorization", "Content-Type"])

    def usuario_autenticado(request: Request) -> dict:
        if cfg["auth"]["modo"] == "desligado":
            return {"uid": "local"}
        cab = request.headers.get("authorization", "")
        if not cab.lower().startswith("bearer "):
            raise HTTPException(401, "Autenticação necessária")
        try:
            usuario = app.state.verificar_token(cab[7:].strip())
        except Exception:
            raise HTTPException(401, "Token inválido ou expirado")
        if not email_permitido(usuario.get("email"), permitidos):
            raise HTTPException(403, "Esta conta não tem acesso. Peça ao administrador para incluir seu e-mail.")
        if usuario.get("email") and usuario.get("email_verified") is False and permitidos:
            raise HTTPException(403, "Confirme seu e-mail antes de entrar.")
        return usuario

    def estado_da_loja(loja: str, _u: dict = Depends(usuario_autenticado)) -> EstadoLoja:
        e = registro.obter(loja)
        if e is None:
            raise HTTPException(404, f"Loja desconhecida: {loja}")
        return e

    @app.get("/health")
    def health():
        return {"ok": True, "mqtt_conectado": bool(getattr(assinante, "conectado", False)),
                "armazenamento": cfg["armazenamento"]["tipo"], "versao": __version__}

    @app.get("/api/lojas")
    def lojas(_u: dict = Depends(usuario_autenticado)):
        return {"lojas": [e.loja for e in registro.todas()]}

    @app.get("/api/lojas/{loja}/ao-vivo")
    def ao_vivo(e: EstadoLoja = Depends(estado_da_loja)):
        return e.ao_vivo_api()

    @app.get("/api/lojas/{loja}/status")
    def status(e: EstadoLoja = Depends(estado_da_loja)):
        return e.status_api()

    @app.get("/api/lojas/{loja}/analise")
    def analise(minutos: int = Query(...), ate: float | None = Query(None),
                e: EstadoLoja = Depends(estado_da_loja)):
        if minutos not in PERIODOS_MIN:
            raise HTTPException(422, f"minutos precisa ser um de {list(PERIODOS_MIN)}")
        fim = float(ate) if ate is not None else app.state.relogio()
        chave = (minutos, e.versao, None if ate is None else round(fim, 3))
        with cache_lock:
            em_cache = e.cache.get(chave)
            if em_cache and app.state.relogio() - em_cache[1] <= cfg["backend"]["cache_analise_s"]:
                return em_cache[0]
        de = fim - minutos * 60
        docs = e.documentos_periodo(de, fim)
        with e.lock:
            parametros, limites = dict(e.parametros), e.limites
            zonas = e._zonas_efetivas(limites)
        resultado = analisar(docs, parametros, zonas, limites, de, fim)
        resultado["config_versao"] = e.versao
        with cache_lock:
            e.cache[chave] = (resultado, app.state.relogio())
        return resultado

    @app.get("/api/lojas/{loja}/config")
    def config(e: EstadoLoja = Depends(estado_da_loja)):
        return e.config_api()

    @app.put("/api/lojas/{loja}/config")
    def salvar_config(corpo: CorpoConfig, e: EstadoLoja = Depends(estado_da_loja)):
        zonas = None if corpo.restaurar_zonas else (corpo.zonas if corpo.zonas is not None else ...)
        try:
            return e.atualizar_config(zonas=zonas, parametros=corpo.parametros, cameras=corpo.cameras)
        except ValueError as ex:
            raise HTTPException(422, str(ex))

    @app.get("/api/lojas/{loja}/imagens")
    def imagens(e: EstadoLoja = Depends(estado_da_loja)):
        return e.imagens_api()

    @app.post("/api/lojas/{loja}/simulacao")
    def simulacao(corpo: CorpoSimulacao, e: EstadoLoja = Depends(estado_da_loja)):
        agora = app.state.relogio()
        if not assinante.publicar_comando(e.loja, corpo.ligada, agora):
            raise HTTPException(503, "Broker MQTT indisponível: o comando não foi enviado")
        e.repo.salvar_config(e.loja, {"simulacao": {"ligada": corpo.ligada, "atualizado_ts": agora}})
        return {"ligada": corpo.ligada, "publicado": True}

    @app.post("/api/lojas/{loja}/cameras/{cam_id}/calibracao")
    async def calibracao(cam_id: str, arquivo: UploadFile = File(...), e: EstadoLoja = Depends(estado_da_loja)):
        bruto = await arquivo.read(TAMANHO_MAX_CALIBRACAO + 1)
        if len(bruto) > TAMANHO_MAX_CALIBRACAO:
            raise HTTPException(422, "Arquivo maior que 2 MB")
        try:
            dados = json.loads(bruto.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as ex:
            raise HTTPException(422, f"JSON inválido: {ex}")
        try:
            calib, formato = calib_de_upload(dados, cam_id)
        except (ValueError, KeyError, TypeError) as ex:
            raise HTTPException(422, str(ex))
        try:
            aplicada = e.aplicar_calibracao(calib.cam_id, calib)
        except Exception as ex:
            log.exception("Falha ao aplicar a calibração de %s", cam_id)
            raise HTTPException(422, f"Calibração não aplicável: {ex}")
        return {"cam_id": calib.cam_id, "formato_origem": formato, "largura": calib.largura,
                "altura": calib.altura, "aplicada": aplicada}

    return app
