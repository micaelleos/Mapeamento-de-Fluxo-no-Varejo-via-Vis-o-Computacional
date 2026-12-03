#!/usr/bin/env bash
# Build + deploy do backend no Cloud Run (1 instância fixa, CPU sempre alocada).
#   cp deploy/env.exemplo deploy/env && $EDITOR deploy/env && bash deploy/cloud_run.sh
# Pré-requisitos (uma vez): veja deploy/README.md (Firestore, segredos, permissões).
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f deploy/env ] || { echo "Crie deploy/env a partir de deploy/env.exemplo"; exit 1; }
set -a; . deploy/env; set +a
CORS_ORIGENS="${CORS_ORIGENS:-https://${PROJETO}.web.app,https://${PROJETO}.firebaseapp.com}"

IMAGEM="${REGIAO}-docker.pkg.dev/${PROJETO}/varejo/backend:$(git rev-parse --short HEAD 2>/dev/null || date +%s)"

gcloud config set project "$PROJETO" >/dev/null
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com firestore.googleapis.com >/dev/null
gcloud artifacts repositories describe varejo --location "$REGIAO" >/dev/null 2>&1 || \
  gcloud artifacts repositories create varejo --repository-format docker --location "$REGIAO"

CB=$(mktemp)
trap 'rm -f "$CB"' EXIT
cat > "$CB" <<YAML
steps:
- name: gcr.io/cloud-builders/docker
  args: [build, -f, backend/Dockerfile, -t, "$IMAGEM", .]
images: ["$IMAGEM"]
YAML
gcloud builds submit --config "$CB" .

# vírgulas em CORS_ORIGENS: usa ^;^ como separador de --set-env-vars
gcloud run deploy "$SERVICO" \
  --image "$IMAGEM" --region "$REGIAO" --allow-unauthenticated \
  --min-instances 1 --max-instances 1 --no-cpu-throttling --cpu 1 --memory 1Gi \
  --set-env-vars "^;^CONFIG=configs/backend_nuvem.yaml;FIREBASE_PROJETO=${PROJETO};LOJA=${LOJA};CORS_ORIGENS=${CORS_ORIGENS};PLANTA_LIMITES=${PLANTA_LIMITES:-auto};CALIBRACAO_ARQUIVO=${CALIBRACAO_ARQUIVO:-};AUTH_PERMITIDOS=${AUTH_PERMITIDOS:-};MQTT_PORTA=8883;MQTT_TLS=true" \
  --set-secrets "MQTT_HOST=${SEGREDO_MQTT_HOST}:latest,MQTT_USUARIO_BACKEND=${SEGREDO_MQTT_USUARIO}:latest,MQTT_SENHA_BACKEND=${SEGREDO_MQTT_SENHA}:latest"

URL=$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format 'value(status.url)')
echo "Backend: $URL"
curl -s "$URL/health"; echo
