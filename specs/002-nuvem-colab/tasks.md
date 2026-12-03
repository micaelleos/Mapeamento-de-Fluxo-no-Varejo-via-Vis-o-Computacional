# Tasks: Loja no Colab e backend na nuvem

**Input**: `specs/002-nuvem-colab/` (spec.md, plan.md)

## Phase 1: Setup

- [x] T001 Criar a pasta `deploy/` e `deploy/env.exemplo` (PROJETO, REGIAO, SERVICO, LOJA,
  CORS_ORIGENS, nomes dos segredos).

## Phase 2: User Story 1 - Servidor da loja no Colab (P1) 🎯 MVP

**Independent Test**: executar `servidor_loja/colab.ipynb` no Colab com GPU e ver detecções no
broker e o status com a GPU.

- [x] T002 [US1] Criar `servidor_loja/colab.ipynb` com as células:
  1. intro;
  2. GPU (`nvidia-smi`, aviso de CPU);
  3. parâmetros em formulário (pasta do Drive, loja, modelo, fps, ramo);
  4. montar o Drive;
  5. clonar e instalar `.[loja]`;
  6. segredos via `google.colab.userdata` (`MQTT_HOST`, `MQTT_USUARIO`, `MQTT_SENHA`, opcional
     `MQTT_PORTA`), com mensagem clara se faltar;
  7. download opcional da `scene_071` (`HF_TOKEN`);
  8. descobrir câmeras e copiar para `/content/videos`;
  9. gerar `/content/loja.yaml` (fonte de arquivos, `tempo_real` e `repetir`, YOLO em `cuda:0` ou
     `cpu`, MQTT TLS);
  10. prévia: YOLO num frame por câmera, desenhado com matplotlib;
  11. rodar `ServidorLoja(...).executar()` com `KeyboardInterrupt` → `parar()`.
- [x] T003 [P] [US1] Criar `tests/test_notebook_colab.py`: o JSON é válido (nbformat 4), as células
  de código compilam (com as linhas `!`/`%` removidas), não há credencial literal (padrões de
  senha/host EMQX) e a última célula usa `ServidorLoja`.
- [x] T004 [US1] Atualizar `servidor_loja/README.md` com o passo a passo do Colab (segredos,
  formato das pastas no Drive).

## Phase 3: User Story 2 - Backend na nuvem (P1)

**Independent Test**: `deploy/cloud_run.sh` com variáveis válidas; `/health` mostra
`mqtt_conectado: true`; sem token, 401.

- [x] T005 [US2] Criar `deploy/cloud_run.sh`:
  - `set -euo pipefail`, lê `deploy/env` (cópia de `env.exemplo`);
  - habilita as APIs (run, cloudbuild, secretmanager, firestore);
  - `gcloud builds submit` com `backend/Dockerfile` (`cloudbuild` inline via `--config` gerado);
  - `gcloud run deploy` com `--min-instances=1 --max-instances=1 --no-cpu-throttling`,
    `--set-secrets` para as variáveis `MQTT_*` e `--set-env-vars` para `CONFIG=configs/backend_nuvem.yaml`,
    `FIREBASE_PROJETO`, `LOJA` e `CORS_ORIGENS`;
  - imprime a URL.
- [x] T006 [US2] Criar `deploy/README.md`:
  - criar o projeto Firebase;
  - Firestore em modo nativo;
  - Auth por e-mail e senha, com usuários criados no console;
  - criar os segredos (`gcloud secrets create ... --data-file=-`);
  - papéis da conta de serviço do Cloud Run (`roles/datastore.user`,
    `roles/secretmanager.secretAccessor`);
  - testar `/health`;
  - custos e como desligar (`min-instances=0`).

## Phase 4: Polish

- [x] T007 Atualizar `docs/roadmap.md` (o notebook está no plano: marcar o dia 3 como implementado) e
  `README.md` (link para o `deploy/`).
- [x] T008 Rodar `pytest`.

## Dependencies

T001 → T005 e T006. T002 → T003 e T004. As fases 2 e 3 são independentes.
