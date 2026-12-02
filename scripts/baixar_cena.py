"""Baixa uma cena do NVIDIA PhysicalAI-SmartSpaces (Hugging Face) no layout esperado pelos configs.

    python scripts/baixar_cena.py --cena scene_071 --destino dados/scene_071 \
        --cameras camera_0644 camera_0645 camera_0646 camera_0647

O dataset exige aceitar a licença no site do Hugging Face e um token (``huggingface-cli login``).
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cena", default="scene_071")
    ap.add_argument("--split", default="test", help="train | val | test")
    ap.add_argument("--versao", default="MTMC_Tracking_2024")
    ap.add_argument("--destino", default="dados/scene_071")
    ap.add_argument("--cameras", nargs="*", default=None, help="padrão: todas")
    a = ap.parse_args()

    from huggingface_hub import snapshot_download
    prefixo = f"{a.versao}/{a.split}/{a.cena}"
    padroes = [f"{prefixo}/calibration*.json", f"{prefixo}/ground_truth*", f"{prefixo}/map*"]
    padroes += [f"{prefixo}/{c}/*" for c in a.cameras] if a.cameras else [f"{prefixo}/camera_*/*"]
    tmp = Path(a.destino).parent / ".hf_cache"
    snapshot_download("nvidia/PhysicalAI-SmartSpaces", repo_type="dataset", allow_patterns=padroes,
                      local_dir=tmp)
    origem, destino = tmp / prefixo, Path(a.destino)
    destino.mkdir(parents=True, exist_ok=True)
    for item in origem.iterdir():
        alvo = destino / item.name
        if alvo.exists():
            shutil.rmtree(alvo) if alvo.is_dir() else alvo.unlink()
        shutil.move(str(item), alvo)
    print(f"Cena em {destino.resolve()}:", sorted(p.name for p in destino.iterdir()))


if __name__ == "__main__":
    main()
