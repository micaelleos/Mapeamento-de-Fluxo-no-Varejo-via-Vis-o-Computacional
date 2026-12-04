"""Calibração das câmeras e homografias imagem ↔ planta (plano do piso, Z = 0).

Dois formatos de entrada:
- ``nvidia``: o ``calibration_2025_format.json`` do dataset (K e [R|t] por câmera);
- ``homografias``: um JSON por câmera com ``H_img2piso`` (lojas reais, calibradas com
  ``scripts/calibrar_homografia.py`` a partir de pontos clicados na imagem e na planta).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np


def normalizar_cam_id(nome) -> str:
    """'Camera_0644', 'camera_0644', 644 ou '644' -> 'camera_0644'. Nomes sem número são mantidos."""
    numeros = re.findall(r"\d+", str(nome))
    if not numeros:
        return str(nome)
    return f"camera_{int(numeros[-1]):04d}"


@dataclass
class CameraCalib:
    cam_id: str
    H_piso2img: np.ndarray            # (X, Y, 1) em metros -> pixel (homogêneo)
    H_img2piso: np.ndarray            # pixel -> (X, Y, 1) em metros
    largura: int = 1920
    altura: int = 1080
    fps: float = 30.0
    K: np.ndarray | None = None
    Rt: np.ndarray | None = None

    @property
    def centro_optico(self) -> np.ndarray | None:
        if self.Rt is None:
            return None
        R, t = self.Rt[:, :3], self.Rt[:, 3]
        return -R.T @ t

    def escalar_para(self, largura: int, altura: int) -> "CameraCalib":
        """Mesma câmera vista em outra resolução (ex.: substream do NVR em 1280x720)."""
        if (largura, altura) == (self.largura, self.altura):
            return self
        S = np.diag([largura / self.largura, altura / self.altura, 1.0])
        return CameraCalib(self.cam_id, S @ self.H_piso2img, self.H_img2piso @ np.linalg.inv(S),
                           largura, altura, self.fps, self.K, self.Rt)


def projetar_pontos(H: np.ndarray, pts) -> tuple[np.ndarray, np.ndarray]:
    """Aplica H a N pontos 2D. Retorna (pontos (N,2), w (N,)); w > 0 = ponto válido à frente da câmera."""
    pts = np.asarray(pts, dtype=float).reshape(-1, 2)
    homog = np.c_[pts, np.ones(len(pts))] @ H.T
    w = homog[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        return homog[:, :2] / w[:, None], w


def _atributos(sensor: dict) -> dict:
    attrs = sensor.get("attributes", [])
    if isinstance(attrs, dict):
        return attrs
    return {a["name"]: a.get("value") for a in attrs if isinstance(a, dict) and "name" in a}


def calibs_de_dict_nvidia(dados: dict) -> dict[str, CameraCalib]:
    """Calibrações do JSON do NVIDIA PhysicalAI-SmartSpaces. H vem de P = K[R|t] com Z = 0."""
    calibs = {}
    for s in dados.get("sensors", []):
        if str(s.get("type", "camera")).lower() != "camera":
            continue
        cam_id = normalizar_cam_id(s.get("id") or s.get("name"))
        K = np.asarray(s["intrinsicMatrix"], float)
        Rt = np.asarray(s["extrinsicMatrix"], float)
        H_piso2img = (K @ Rt)[:, [0, 1, 3]]        # sem normalizar: preserva o sinal da profundidade
        a = _atributos(s)
        calibs[cam_id] = CameraCalib(
            cam_id, H_piso2img, np.linalg.inv(H_piso2img),
            int(float(a.get("frameWidth", 1920))), int(float(a.get("frameHeight", 1080))),
            float(a.get("fps", 30.0)), K, Rt)
    return dict(sorted(calibs.items()))


def carregar_calibracao_nvidia(caminho_json) -> dict[str, CameraCalib]:
    with open(caminho_json, encoding="utf-8") as f:
        return calibs_de_dict_nvidia(json.load(f))


def calcular_homografia(pts_img, pts_piso) -> np.ndarray:
    """H_img2piso a partir de ≥4 pares (pixel, metro), com RANSAC. Ajusta o sinal para w > 0."""
    import cv2
    pts_img = np.asarray(pts_img, np.float64)
    pts_piso = np.asarray(pts_piso, np.float64)
    if len(pts_img) < 4:
        raise ValueError("São necessários pelo menos 4 pares de pontos")
    H, _ = cv2.findHomography(pts_img, pts_piso, cv2.RANSAC, 0.05)
    if H is None:
        raise ValueError("Não foi possível estimar a homografia (pontos colineares?)")
    _, w = projetar_pontos(H, pts_img)
    return H if np.median(w) > 0 else -H


def salvar_homografia(caminho, cam_id, H_img2piso, largura, altura, pts_img=None, pts_piso=None):
    dados = {"cam_id": cam_id, "largura": largura, "altura": altura,
             "H_img2piso": np.asarray(H_img2piso).tolist()}
    if pts_img is not None:
        dados["pontos"] = {"imagem": np.asarray(pts_img).tolist(), "piso": np.asarray(pts_piso).tolist()}
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    Path(caminho).write_text(json.dumps(dados, indent=2), encoding="utf-8")


def calib_de_dict_homografia(d: dict, cam_id_padrao: str | None = None) -> CameraCalib:
    """Formato de ``salvar_homografia``: {cam_id, largura, altura, H_img2piso 3x3}."""
    H = np.asarray(d["H_img2piso"], float)
    if H.shape != (3, 3):
        raise ValueError(f"H_img2piso precisa ser 3x3 (veio {H.shape})")
    cam_id = normalizar_cam_id(d.get("cam_id") or cam_id_padrao)
    if abs(np.linalg.det(H)) < 1e-12:
        raise ValueError("H_img2piso é singular (não inversível)")
    return CameraCalib(cam_id, np.linalg.inv(H), H, int(d.get("largura", 1920)), int(d.get("altura", 1080)),
                       float(d.get("fps", 30.0)))


def calib_de_dict_mtmc2024(d: dict, cam_id: str, largura: int = 1920, altura: int = 1080) -> CameraCalib:
    """``camera_XXXX/calibration.json`` do MTMC_Tracking_2024: ``homography matrix`` (chão -> imagem, 3x3)
    e/ou ``camera projection matrix`` (3x4). Não traz id nem resolução: usa ``cam_id`` e 1920x1080
    (a resolução real é ajustada depois pela cena). A matriz vem normalizada (h33 = 1), o que pode
    inverter o sinal de w; corrige para que o chão à frente da câmera tenha w > 0."""
    if "homography matrix" in d:
        H_piso2img = np.asarray(d["homography matrix"], float)
    else:
        P = np.asarray(d["camera projection matrix"], float)
        if P.shape != (3, 4):
            raise ValueError(f"camera projection matrix precisa ser 3x4 (veio {P.shape})")
        H_piso2img = P[:, [0, 1, 3]]
    if H_piso2img.shape != (3, 3):
        raise ValueError(f"homography matrix precisa ser 3x3 (veio {H_piso2img.shape})")
    if abs(np.linalg.det(H_piso2img)) < 1e-12:
        raise ValueError("homography matrix é singular (não inversível)")
    H_img2piso = np.linalg.inv(H_piso2img)
    _, w = projetar_pontos(H_img2piso, [[largura / 2, altura * 0.9]])
    if w[0] < 0:
        H_piso2img, H_img2piso = -H_piso2img, -H_img2piso
    return CameraCalib(normalizar_cam_id(cam_id), H_piso2img, H_img2piso, largura, altura)


def carregar_homografias(diretorio) -> dict[str, CameraCalib]:
    """Lê <diretorio>/*.json no formato de ``salvar_homografia``."""
    calibs = {}
    for arq in sorted(Path(diretorio).glob("*.json")):
        c = calib_de_dict_homografia(json.loads(arq.read_text(encoding="utf-8")), arq.stem)
        calibs[c.cam_id] = c
    return calibs


def validar_calibracao(calib: CameraCalib, cam_id_esperado: str | None = None) -> CameraCalib:
    """Levanta ``ValueError`` (mensagem em português) se a calibração não servir para a projeção."""
    if cam_id_esperado and normalizar_cam_id(cam_id_esperado) != calib.cam_id:
        raise ValueError(f"O arquivo é da câmera {calib.cam_id}, não de {normalizar_cam_id(cam_id_esperado)}")
    if calib.largura <= 0 or calib.altura <= 0:
        raise ValueError("Largura e altura precisam ser maiores que zero")
    H = np.asarray(calib.H_img2piso, float)
    if H.shape != (3, 3) or not np.all(np.isfinite(H)) or abs(np.linalg.det(H)) < 1e-12:
        raise ValueError("A homografia precisa ser 3x3, finita e inversível")
    _, w = projetar_pontos(H, [[calib.largura / 2, calib.altura * 0.9]])
    if not w[0] > 0:
        raise ValueError("O chão perto do centro da imagem projeta atrás da câmera: homografia com sinal "
                         "invertido ou pontos errados")
    return calib


def calib_de_upload(dados: dict, cam_id: str) -> tuple[CameraCalib, str]:
    """Aceita o JSON do dataset NVIDIA (``sensors``, da cena inteira), o ``calibration.json`` por câmera
    do MTMC_Tracking_2024 (``homography matrix``) ou o de homografia (``H_img2piso``)."""
    if not isinstance(dados, dict):
        raise ValueError("O arquivo precisa ser um objeto JSON")
    cam_id = normalizar_cam_id(cam_id)
    if "sensors" in dados:
        calibs = calibs_de_dict_nvidia(dados)
        if cam_id not in calibs:
            raise ValueError(f"A câmera {cam_id} não está no arquivo (há {', '.join(list(calibs)[:6])}...)")
        return validar_calibracao(calibs[cam_id], cam_id), "nvidia"
    if "H_img2piso" in dados:
        return validar_calibracao(calib_de_dict_homografia(dados, cam_id), cam_id), "homografia"
    if "homography matrix" in dados or "camera projection matrix" in dados:
        return validar_calibracao(calib_de_dict_mtmc2024(dados, cam_id), cam_id), "nvidia_2024"
    raise ValueError("Formato não reconhecido: esperado 'sensors' (NVIDIA), 'homography matrix' "
                     "(calibration.json por câmera) ou 'H_img2piso' (homografia)")


def calib_para_dict(calib: CameraCalib, origem: str = "upload") -> dict:
    """Forma armazenada (data-model.md, Câmera.calibracao): H achatada em 9 números."""
    return {"formato": "homografia", "H_img2piso": [float(v) for v in np.asarray(calib.H_img2piso).ravel()],
            "largura": int(calib.largura), "altura": int(calib.altura), "origem": origem}


def calib_de_armazenada(cam_id: str, d: dict) -> CameraCalib:
    H = np.asarray(d["H_img2piso"], float).reshape(3, 3)
    return CameraCalib(normalizar_cam_id(cam_id), np.linalg.inv(H), H, int(d["largura"]), int(d["altura"]))


def carregar_calibracoes(cfg_calib: dict) -> dict[str, CameraCalib]:
    formato = cfg_calib.get("formato", "nvidia")
    if formato == "nvidia":
        return carregar_calibracao_nvidia(cfg_calib["arquivo"])
    if formato == "homografias":
        return carregar_homografias(cfg_calib["diretorio"])
    raise ValueError(f"Formato de calibração desconhecido: {formato}")
