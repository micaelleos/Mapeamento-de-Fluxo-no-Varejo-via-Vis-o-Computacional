"""O processador da loja: recebe um ``Instante`` (frames de várias câmeras) e devolve as pessoas na planta.

    detecção → projeção homográfica → fusão multicâmera → rastreamento
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .analytics import zonas_em_grade
from .calibracao import CameraCalib, carregar_calibracoes
from .deteccao import criar_detector
from .fontes.base import Instante
from .geometria import (calcular_limites, fundir_multicamera, gerar_planta_de_fundo,
                        limites_do_campo_de_visao, projetar_deteccoes)
from .rastreamento import RastreadorPlanta

log = logging.getLogger(__name__)


@dataclass
class Resultado:
    ts: float
    frame_idx: int
    deteccoes: pd.DataFrame
    pessoas: pd.DataFrame            # x_m, y_m, n_cameras, cameras, conf_media, track_id
    cameras: list[str]
    lat_ms: float
    tempos_ms: dict = field(default_factory=dict)


class Processador:
    def __init__(self, cfg: dict, calibs: dict[str, CameraCalib] | None = None, detector=None):
        self.cfg = cfg
        self.cameras = [c["cam_id"] for c in cfg["cameras"]]
        todas = calibs if calibs is not None else carregar_calibracoes(cfg["calibracao"])
        faltando = [c for c in self.cameras if c not in todas]
        if faltando:
            raise KeyError(f"Câmeras sem calibração: {faltando}. Disponíveis: {sorted(todas)[:8]}...")
        self.calibs = {c: todas[c] for c in self.cameras}
        self.detector = detector if detector is not None else criar_detector(cfg)
        self.rastreador = RastreadorPlanta(**cfg["rastreamento"])
        self.limites = None
        self.zonas: dict = {}
        self.planta: np.ndarray | None = None
        self._preparado = False

    # ------------------------------------------------------------------------------------
    def preparar(self, instante: Instante) -> dict:
        """No primeiro instante: ajusta a calibração à resolução real, define limites, zonas e planta."""
        for p in instante.pacotes:
            h, w = p.frame.shape[:2]
            self.calibs[p.cam_id] = self.calibs[p.cam_id].escalar_para(w, h)

        pl = self.cfg["planta"]
        if isinstance(pl["limites"], (list, tuple)):
            self.limites = tuple(map(float, pl["limites"]))
        elif pl.get("ground_truth") and Path(pl["ground_truth"]).exists():
            from .ground_truth import carregar_ground_truth, gt_no_mundo
            gt = gt_no_mundo(carregar_ground_truth(pl["ground_truth"], self.cameras))
            self.limites = calcular_limites(gt[["x_m", "y_m"]].to_numpy(), pl["margem_m"])
        else:
            self.limites = limites_do_campo_de_visao(self.calibs, pl["margem_m"], prof_max=pl.get("prof_max_m", 25))
        zonas = self.cfg["zonas"]
        self.zonas = zonas_em_grade(self.limites) if zonas in (None, "auto") else \
            {k: list(map(float, v)) for k, v in zonas.items()}
        self.planta = gerar_planta_de_fundo({p.cam_id: p.frame for p in instante.pacotes}, self.calibs,
                                            self.limites, pl["px_por_m"])
        self._preparado = True
        log.info("Limites da planta: x=[%.1f, %.1f] y=[%.1f, %.1f]", *self.limites)
        return {"limites": self.limites, "zonas": self.zonas, "planta": self.planta}

    def processar(self, instante: Instante) -> Resultado:
        if not self._preparado:
            self.preparar(instante)
        t0 = time.perf_counter()
        det = self.detector(instante.pacotes)
        t1 = time.perf_counter()
        det = projetar_deteccoes(det, self.calibs, self.limites, self.cfg["detector"]["descartar_pes_cortados"])
        pessoas = fundir_multicamera(det[det.valido], self.cfg["fusao"]["dist_m"])
        ids = self.rastreador.atualizar(instante.ts, pessoas[["x_m", "y_m"]].to_numpy(float))
        pessoas["track_id"] = [i for i, _, _ in ids]
        pessoas["x_m"] = [x for _, x, _ in ids]          # posição suavizada pelo rastreador
        pessoas["y_m"] = [y for _, _, y in ids]
        t2 = time.perf_counter()
        return Resultado(instante.ts, instante.frame_idx, det, pessoas, [p.cam_id for p in instante.pacotes],
                         (t2 - t0) * 1000, {"deteccao": (t1 - t0) * 1000, "geometria": (t2 - t1) * 1000})
