#!/usr/bin/env bash
# Cria (ou adiciona nova versão de) os segredos do broker no Secret Manager a partir do .env local.
# Usa as credenciais DO BACKEND (MQTT_USUARIO_BACKEND / MQTT_SENHA_BACKEND). Nada é impresso.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . deploy/env; [ -f .env ] && . ./.env; set +a

gravar() {  # nome valor
  local nome="$1" valor="$2"
  [ -n "$valor" ] || { echo "Falta valor para o segredo $nome (confira o .env)"; exit 1; }
  if gcloud secrets describe "$nome" --project "$PROJETO" >/dev/null 2>&1; then
    printf '%s' "$valor" | gcloud secrets versions add "$nome" --project "$PROJETO" --data-file=- >/dev/null
    echo "segredo $nome: nova versão"
  else
    printf '%s' "$valor" | gcloud secrets create "$nome" --project "$PROJETO" --replication-policy=automatic --data-file=- >/dev/null
    echo "segredo $nome: criado"
  fi
}
gcloud services enable secretmanager.googleapis.com --project "$PROJETO" >/dev/null
gravar "$SEGREDO_MQTT_HOST" "${MQTT_HOST:-}"
gravar "$SEGREDO_MQTT_USUARIO" "${MQTT_USUARIO_BACKEND:-}"
gravar "$SEGREDO_MQTT_SENHA" "${MQTT_SENHA_BACKEND:-}"
