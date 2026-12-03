"""Recebe um ``Instante`` (frames de várias câmeras), ou só as detecções dele, e devolve as pessoas na planta.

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
    """Pode rodar inteiro (``processar(instante)``, caminho legado) ou dividido entre a loja, que só
    detecta, e o backend, que chama ``preparar_cena`` + ``processar_deteccoes`` (``sem_detector=True``).
    """

    def __init__(self, cfg: dict, calibs: dict[str, CameraCalib] | None = None, detector=None,
                 sem_detector: bool = False):
        self.cfg = cfg
        self.cameras = [c["cam_id"] for c in cfg["cameras"]]
        todas = calibs if calibs is not None else carregar_calibracoes(cfg["calibracao"])
        faltando = [c for c in self.cameras if c not in todas]
        if faltando and not sem_detector:
            raise KeyError(f"Câmeras sem calibração: {faltando}. Disponíveis: {sorted(todas)[:8]}...")
        self.cameras_sem_calibracao = faltando
        self._calibs_base = {c: todas[c] for c in self.cameras if c in todas}
        self.calibs = dict(self._calibs_base)
        self.detector = detector if (detector is not None or sem_detector) else criar_detector(cfg)
        self.rastreador = RastreadorPlanta(**cfg["rastreamento"])
        self.limites = None
        self.zonas: dict = {}
        self.planta: np.ndarray | None = None
        self._preparado = False

    # ------------------------------------------------------------------------------------
    def preparar(self, instante: Instante) -> dict:
        """No primeiro instante: ajusta a calibração à resolução real, define limites, zonas e planta."""
        resolucoes = {p.cam_id: (p.frame.shape[1], p.frame.shape[0]) for p in instante.pacotes}
        return self.preparar_cena(resolucoes, {p.cam_id: p.frame for p in instante.pacotes})

    def preparar_cena(self, resolucoes: dict[str, tuple[int, int]],
                      frames: dict[str, np.ndarray] | None = None) -> dict:
        """Escala as calibrações para a resolução real (w, h) de cada câmera e define limites, zonas e
        planta. ``frames`` pode ter resolução menor que a real (JPEG reduzido): só serve para a planta."""
        self.calibs = {c: (cal.escalar_para(*resolucoes[c]) if c in resolucoes else cal)
                       for c, cal in self._calibs_base.items()}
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
        self.zonas = zonas_em_grade(self.limites) if zonas in (None, "auto", {}) else \
            {k: list(map(float, v)) for k, v in zonas.items()}
        self.planta = gerar_planta_de_fundo(frames, self.calibs, self.limites, pl["px_por_m"]) if frames else None
        self._preparado = True
        log.info("Limites da planta: x=[%.1f, %.1f] y=[%.1f, %.1f]", *self.limites)
        return {"limites": self.limites, "zonas": self.zonas, "planta": self.planta}

    def redefinir_calibracoes(self, calibs: dict[str, CameraCalib]):
        """Troca as calibrações (ex.: upload pelo site). Exige ``preparar_cena`` de novo."""
        self._calibs_base = {c: calibs[c] for c in self.cameras if c in calibs}
        self.cameras_sem_calibracao = [c for c in self.cameras if c not in calibs]
        self.calibs = dict(self._calibs_base)
        self._preparado = False

    def processar(self, instante: Instante) -> Resultado:
        if not self._preparado:
            self.preparar(instante)
        t0 = time.perf_counter()
        det = self.detector(instante.pacotes)
        t1 = time.perf_counter()
        r = self.processar_deteccoes(instante.ts, det, [p.cam_id for p in instante.pacotes])
        r.frame_idx = instante.frame_idx
        r.tempos_ms = {"deteccao": (t1 - t0) * 1000, "geometria": r.tempos_ms["geometria"]}
        r.lat_ms = (time.perf_counter() - t0) * 1000
        return r

    def processar_deteccoes(self, ts: float, det: pd.DataFrame, cameras: list[str]) -> Resultado:
        """Projeção → fusão multicâmera → rastreamento. ``det`` tem as colunas de ``COLUNAS_DET``
        (``pe_x``, ``pe_y``, ``pe_cortado``, ``cam_id``, ``conf`` bastam)."""
        t1 = time.perf_counter()
        det = det[det.cam_id.isin(list(self.calibs))]
        det = projetar_deteccoes(det, self.calibs, self.limites, self.cfg["detector"]["descartar_pes_cortados"])
        pessoas = fundir_multicamera(det[det.valido], self.cfg["fusao"]["dist_m"])
        ids = self.rastreador.atualizar(ts, pessoas[["x_m", "y_m"]].to_numpy(float))
        pessoas["track_id"] = [i for i, _, _ in ids]
        pessoas["x_m"] = [x for _, x, _ in ids]          # posição suavizada pelo rastreador
        pessoas["y_m"] = [y for _, _, y in ids]
        t2 = time.perf_counter()
        return Resultado(ts, -1, det, pessoas, list(cameras), (t2 - t1) * 1000, {"geometria": (t2 - t1) * 1000})
