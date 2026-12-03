# Implementation Plan: Loja no Colab e backend na nuvem

**Branch**: `002-nuvem-colab` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

## Summary

Esta feature cria três coisas:
- `servidor_loja/colab.ipynb`: monta o Drive, clona o repositório, instala `.[loja]`, lê os segredos,
  copia os vídeos, gera o YAML da loja, mostra uma prévia do YOLO e chama `ServidorLoja.executar()`;
- `deploy/`: script `gcloud` para Cloud Build + Cloud Run com segredos do Secret Manager, mais um
  passo a passo do Firebase;
- um teste que valida a estrutura do notebook.

Nenhuma mudança na arquitetura da feature 001.

## Technical Context

**Language/Version**: Python 3.10+ (Colab usa 3.11/3.12)

**Primary Dependencies**: `varejo-cv[loja]` (ultralytics, psutil, nvidia-ml-py), `google.colab`
(drive, userdata), `huggingface_hub` (download opcional), gcloud CLI.

**Storage**: Drive (vídeos), `/content` (cópia local e buffer da `CaixaDeSaida`), Firestore (backend).

**Testing**: pytest valida o JSON do notebook (células, sem segredos, usa `ServidorLoja`). Execução
real só no Colab.

**Target Platform**: Google Colab com GPU T4; Cloud Run (região `southamerica-east1`).

**Project Type**: notebook + scripts de implantação.

**Constraints**: só conexões de saída; segredos fora do código; Cloud Run com `min = max = 1` e
`--no-cpu-throttling`.

## Constitution Check

| Princípio | Avaliação | Status |
|---|---|---|
| I. Simplicidade | Um notebook linear e um script de deploy; sem Terraform | ✅ |
| II. Demo em qualquer máquina | O notebook roda em CPU (aviso) e o compose local continua | ✅ |
| III. Planta em metros | Sem mudança | ✅ |
| IV. Privacidade e segredos | Colab Secrets + Secret Manager; nada versionado | ✅ |

## Project Structure

```text
servidor_loja/colab.ipynb           # NOVO
deploy/
├── README.md                       # passo a passo Firebase/GCP/EMQX
├── cloud_run.sh                    # build + deploy do backend
└── env.exemplo                     # variáveis do script (sem segredos)
tests/test_notebook_colab.py        # NOVO
```

## Complexity Tracking

Nenhuma violação.
