"""Calibra uma câmera de loja real: pontos na imagem ↔ pontos medidos no piso (em metros).

1. Escolha ≥ 4 pontos no CHÃO visíveis na câmera (cantos de gôndola, juntas do piso, marcas de fita),
   bem espalhados, e meça suas coordenadas (x, y) na planta baixa da loja.
2. Rode no modo interativo (clica na imagem e digita as coordenadas) ou passe um JSON de pontos.
3. O script salva ``<saida>/<cam_id>.json`` (usado com ``calibracao.formato: homografias``) e uma
   imagem de conferência com a grade de 1 m projetada sobre a câmera.

    # imagem de um arquivo, pontos clicados
    python scripts/calibrar_homografia.py --cam-id entrada --imagem snapshot.jpg \
        --saida configs/calibracao/loja_centro_01
    # imagem direto do NVR (canal 1 do config) e pontos de um JSON {"imagem": [[u,v],...], "piso": [[x,y],...]}
    python scripts/calibrar_homografia.py --cam-id entrada --config configs/loja_exemplo.yaml --canal 1 \
        --pontos pontos_entrada.json --saida configs/calibracao/loja_centro_01
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from varejo_cv.calibracao import calcular_homografia, projetar_pontos, salvar_homografia


def capturar_do_nvr(config, canal):
    from varejo_cv.config import carregar_config
    from varejo_cv.fontes.nvr import criar_nvr
    cfg = carregar_config(config)
    nvr = criar_nvr(cfg["fonte"]["nvr"])
    cap = cv2.VideoCapture(nvr.url_ao_vivo(canal, substream=False))
    for _ in range(30):  # descarta os primeiros frames até chegar um quadro-chave limpo
        ok, frame = cap.read()
    cap.release()
    if not ok:
        raise SystemExit("Não foi possível ler o canal no NVR")
    return frame


def pontos_interativos(img):
    import matplotlib.pyplot as plt
    print("Clique nos pontos do piso (botão direito ou Enter para terminar; mínimo 4).")
    plt.figure(figsize=(14, 8)); plt.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)); plt.axis("off")
    px = np.array(plt.ginput(n=-1, timeout=0))
    plt.close()
    piso = []
    for i, (u, v) in enumerate(px):
        x, y = map(float, input(f"Ponto {i + 1} em ({u:.0f}, {v:.0f}) px → coordenadas no piso 'x y' (m): ").split())
        piso.append((x, y))
    return px, np.array(piso)


def imagem_conferencia(img, H_img2piso, px, piso, passo_m=1.0):
    H_p2i = np.linalg.inv(H_img2piso)
    saida = img.copy()
    xs, ys = piso[:, 0], piso[:, 1]
    x0, x1 = np.floor(xs.min() - 3), np.ceil(xs.max() + 3)
    y0, y1 = np.floor(ys.min() - 3), np.ceil(ys.max() + 3)
    for x in np.arange(x0, x1 + 1e-9, passo_m):
        a, w = projetar_pontos(H_p2i, np.c_[np.full(50, x), np.linspace(y0, y1, 50)])
        cv2.polylines(saida, [a[w > 0].astype(np.int32)], False, (0, 255, 255), 1, cv2.LINE_AA)
    for y in np.arange(y0, y1 + 1e-9, passo_m):
        a, w = projetar_pontos(H_p2i, np.c_[np.linspace(x0, x1, 50), np.full(50, y)])
        cv2.polylines(saida, [a[w > 0].astype(np.int32)], False, (0, 255, 255), 1, cv2.LINE_AA)
    for (u, v), (x, y) in zip(px, piso):
        cv2.circle(saida, (int(u), int(v)), 6, (0, 0, 255), -1)
        cv2.putText(saida, f"({x:g},{y:g})", (int(u) + 8, int(v) - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    return saida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cam-id", required=True)
    ap.add_argument("--imagem", help="snapshot da câmera (jpg/png)")
    ap.add_argument("--config", help="config da loja, para capturar do NVR")
    ap.add_argument("--canal", type=int)
    ap.add_argument("--pontos", help='JSON {"imagem": [[u,v],...], "piso": [[x,y],...]}; sem isso, modo interativo')
    ap.add_argument("--saida", required=True, help="diretório dos JSONs de calibração da loja")
    a = ap.parse_args()

    img = cv2.imread(a.imagem) if a.imagem else capturar_do_nvr(a.config, a.canal)
    if a.pontos:
        d = json.loads(Path(a.pontos).read_text())
        px, piso = np.asarray(d["imagem"], float), np.asarray(d["piso"], float)
    else:
        px, piso = pontos_interativos(img)

    H = calcular_homografia(px, piso)
    proj, _ = projetar_pontos(H, px)
    erros = np.linalg.norm(proj - piso, axis=1)
    print("Erro de reprojeção por ponto (m):", np.round(erros, 3), f"| médio {erros.mean():.3f} m")
    if erros.max() > 0.3:
        print("⚠️  Algum ponto erra mais de 30 cm: confira se foi clicado no chão e medido corretamente.")

    destino = Path(a.saida) / f"{a.cam_id}.json"
    salvar_homografia(destino, a.cam_id, H, img.shape[1], img.shape[0], px, piso)
    conf = destino.with_suffix(".conferencia.jpg")
    cv2.imwrite(str(conf), imagem_conferencia(img, H, px, piso))
    print(f"Salvo: {destino}\nConferência (grade de 1 m sobre o piso): {conf}")


if __name__ == "__main__":
    main()
