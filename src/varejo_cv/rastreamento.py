"""Rastreamento multiobjeto no plano da planta (metros): velocidade constante + algoritmo Húngaro."""
from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist


class RastreadorPlanta:
    def __init__(self, gate_m=1.5, max_idade_s=2.0, alpha=0.7, **_):
        self.gate_m, self.max_idade_s, self.alpha = gate_m, max_idade_s, alpha
        self.trilhas: dict[int, dict] = {}
        self.proximo_id = 1

    def atualizar(self, t: float, pontos) -> list[tuple[int, float, float]]:
        """Pontos (N,2) do instante ``t`` → ``[(track_id, x, y)]`` na mesma ordem."""
        pontos = np.asarray(pontos, dtype=float).reshape(-1, 2)
        ids = list(self.trilhas)
        prev = np.array([tr["pos"] + tr["vel"] * (t - tr["t"]) for tr in self.trilhas.values()]).reshape(-1, 2)

        par_de = {}
        if len(ids) and len(pontos):
            custo = cdist(prev, pontos)
            for i, j in zip(*linear_sum_assignment(custo)):
                if custo[i, j] <= self.gate_m:
                    par_de[j] = i

        saida = []
        for j, p in enumerate(pontos):
            if j in par_de:
                tid = ids[par_de[j]]
                tr = self.trilhas[tid]
                dt = max(t - tr["t"], 1e-6)
                nova = self.alpha * p + (1 - self.alpha) * prev[par_de[j]]
                tr["vel"] = 0.5 * tr["vel"] + 0.5 * (nova - tr["pos"]) / dt
                tr["pos"], tr["t"] = nova, t
                tr["hits"] += 1
            else:
                tid = self.proximo_id
                self.proximo_id += 1
                self.trilhas[tid] = {"pos": p.copy(), "vel": np.zeros(2), "t": t, "hits": 1, "t0": t}
            saida.append((tid, float(self.trilhas[tid]["pos"][0]), float(self.trilhas[tid]["pos"][1])))

        for tid in [k for k, tr in self.trilhas.items() if t - tr["t"] > self.max_idade_s]:
            del self.trilhas[tid]
        return saida
