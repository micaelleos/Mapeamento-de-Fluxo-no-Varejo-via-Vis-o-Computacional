"""Uso de CPU, RAM e GPU da máquina da loja (Colab, PC ou contêiner). Nunca levanta exceção."""
from __future__ import annotations

_nvml = {"iniciado": False, "ok": False}


def _gpu() -> dict:
    vazio = {"gpu_nome": None, "gpu_pct": None, "gpu_mem_pct": None}
    try:
        import pynvml
        if not _nvml["iniciado"]:
            _nvml["iniciado"] = True
            pynvml.nvmlInit()
            _nvml["ok"] = True
        if not _nvml["ok"]:
            return vazio
        h = pynvml.nvmlDeviceGetHandleByIndex(0)
        nome = pynvml.nvmlDeviceGetName(h)
        util = pynvml.nvmlDeviceGetUtilizationRates(h)
        mem = pynvml.nvmlDeviceGetMemoryInfo(h)
        return {"gpu_nome": nome.decode() if isinstance(nome, bytes) else str(nome),
                "gpu_pct": float(util.gpu), "gpu_mem_pct": round(100.0 * mem.used / max(mem.total, 1), 1)}
    except Exception:
        return vazio


def medir_recursos() -> dict:
    saida = {"cpu_pct": None, "ram_pct": None}
    try:
        import psutil
        saida = {"cpu_pct": float(psutil.cpu_percent(interval=None)), "ram_pct": float(psutil.virtual_memory().percent)}
    except Exception:
        pass
    return {**saida, **_gpu()}


def dispositivo_detector(cfg: dict) -> str:
    d = cfg["detector"]
    if d["tipo"] != "yolo":
        return "cpu"
    if d.get("device"):
        return str(d["device"])
    try:
        import torch
        return "cuda:0" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"
