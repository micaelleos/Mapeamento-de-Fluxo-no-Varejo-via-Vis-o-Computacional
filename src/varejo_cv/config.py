"""Leitura da configuração YAML de uma loja/cena, com valores padrão e variáveis de ambiente."""
from __future__ import annotations

import copy
import os
import re
from pathlib import Path
from typing import Any

import yaml

PADRAO: dict[str, Any] = {
    "loja": "loja",
    "fonte": {
        "tipo": "arquivos",            # arquivos | nvr_ao_vivo | nvr_gravacao
        "diretorio": None,             # arquivos: <diretorio>/<cam_id>/video.mp4
        "nvr": {"marca": "hikvision", "host": "localhost", "porta_rtsp": 554, "porta_http": 80,
                "usuario": "", "senha": "", "modelo_url": None},
        "decodificador": "opencv",     # opencv | ffmpeg | ffmpeg_cuda
        "substream": True,
        "fps_amostragem": 2.0,
        "tempo_real": False,           # arquivos: espera o relógio como se fosse ao vivo
        "repetir": False,              # arquivos: recomeça o vídeo ao terminar (demonstração contínua)
        "inicio_s": 0.0,
        "duracao_s": None,
        "relogio_inicio": None,        # ISO 8601; horário real do primeiro frame dos arquivos
        "gravacao": {"inicio": None, "fim": None, "diretorio_temp": "dados/gravacoes"},
        "tolerancia_sinc_s": 0.25,
        "idade_max_frame_s": 1.0,
    },
    "cameras": [],                     # [{cam_id: camera_0644, canal: 1}, ...]
    "calibracao": {"formato": "nvidia", "arquivo": None, "diretorio": None},
    "planta": {"limites": "auto", "ground_truth": None, "margem_m": 1.0, "px_por_m": 20},
    "detector": {
        "tipo": "yolo",                # yolo | gt
        "modelo": "yolo11n.pt", "conf": 0.35, "iou": 0.5, "imgsz": 960, "device": None,
        "descartar_pes_cortados": True,
        "gt": {"arquivo": None, "ruido_px": 3.0, "taxa_falha": 0.05, "seed": 0},
    },
    "fusao": {"dist_m": 1.0},
    "rastreamento": {"gate_m": 1.5, "max_idade_s": 2.0, "alpha": 0.7},
    "analytics": {"res_grade_m": 0.25, "sigma_m": 0.5, "janela_vel_s": 2.0, "vel_parado_m_s": 0.3,
                  "permanencia_min_s": 3.0, "min_pontos_trilha": 4},
    "zonas": "auto",                   # "auto" (grade 3x2) ou {nome: [xmin, xmax, ymin, ymax]}
    "saida": {
        "tipo": "mqtt",                # mqtt | jsonl
        "mqtt": {"host": "localhost", "porta": 1883, "topico_base": "varejo", "usuario": None,
                 "senha": None, "tls": False, "client_id": None},
        "buffer": "dados/buffer_{loja}.sqlite",
        "jsonl": "dados/saida_{loja}.jsonl",
        "status_cada_s": 10.0,
    },
    # --- servidor da loja (varejo-loja) ---------------------------------------------------
    "loja_servidor": {"status_cada_s": 5.0, "jpg_lado_max": 640, "jpg_qualidade": 70, "espera_erro_s": 10.0},
    # --- backend (varejo-backend) ---------------------------------------------------------
    "backend": {"offline_apos_s": 15.0, "status_persistir_cada_s": 60.0, "historico_status": 180,
                "trilha_ao_vivo_s": 10.0, "fila_pre_cena": 50, "cache_analise_s": 30.0,
                "client_id": "varejo-backend"},
    "armazenamento": {"tipo": "memoria", "credenciais": None, "projeto": None},   # memoria | firestore
    "auth": {"modo": "firebase",                                                 # firebase | desligado
             "permitidos": []},  # e-mails ou "@dominio" (lista ou texto com vírgulas); vazio = qualquer usuário do projeto
    "api": {"host": "0.0.0.0", "porta": 8080, "cors_origens": []},
}

_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


def _expandir_env(valor):
    """Substitui ${VAR} e ${VAR:-padrão} por variáveis de ambiente (credenciais fora do YAML)."""
    if isinstance(valor, str):
        return _VAR.sub(lambda m: os.environ.get(m.group(1), m.group(2) or ""), valor)
    if isinstance(valor, dict):
        return {k: _expandir_env(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_expandir_env(v) for v in valor]
    return valor


def _mesclar(base: dict, extra: dict) -> dict:
    saida = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(saida.get(k), dict):
            saida[k] = _mesclar(saida[k], v)
        else:
            saida[k] = v
    return saida


def carregar_config(caminho: str | Path, sobrescrever: dict | None = None) -> dict:
    """Lê o YAML, aplica os padrões, expande variáveis de ambiente e resolve caminhos relativos."""
    caminho = Path(caminho)
    with open(caminho, encoding="utf-8") as f:
        bruto = yaml.safe_load(f) or {}
    cfg = _expandir_env(_mesclar(_mesclar(PADRAO, bruto), sobrescrever or {}))
    loja = cfg["loja"]
    for chave in ("buffer", "jsonl"):
        if cfg["saida"].get(chave):
            cfg["saida"][chave] = cfg["saida"][chave].format(loja=loja)
    from .calibracao import normalizar_cam_id  # import tardio para evitar ciclo
    cfg["cameras"] = [dict(c, cam_id=normalizar_cam_id(c["cam_id"]) if "cam_id" in c else
                           normalizar_cam_id(c["canal"])) for c in cfg["cameras"]]
    return cfg
