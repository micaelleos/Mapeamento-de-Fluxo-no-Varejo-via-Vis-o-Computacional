#!/usr/bin/env bash
# Sobe o sistema inteiro na máquina local, sem Docker: broker MQTT (amqtt), ingestão, processador e
# dashboard. Usa a cena sintética e o detector simulado: não precisa de GPU nem do dataset.
#   pip install -e ".[dashboard,dev]"  &&  bash scripts/demo_sem_docker.sh
set -euo pipefail
cd "$(dirname "$0")/.."
export DADOS_DIR="${DADOS_DIR:-dados}"
mkdir -p "$DADOS_DIR" logs

if [ ! -f "$DADOS_DIR/cena_sintetica/ground_truth.txt" ]; then
  echo "Gerando cena sintética (1 min de vídeo, 4 câmeras)..."
  python -m varejo_cv.sintetico "$DADOS_DIR/cena_sintetica" --duracao 60
fi

pids=()
trap 'echo; echo "Encerrando..."; kill "${pids[@]}" 2>/dev/null || true' EXIT INT TERM

amqtt > logs/broker.log 2>&1 & pids+=($!)
sleep 2
varejo-ingestao --db "$DADOS_DIR/varejo.sqlite" --mqtt-host localhost > logs/ingestao.log 2>&1 & pids+=($!)
varejo-processador --config configs/demo_sintetica.yaml > logs/processador.log 2>&1 & pids+=($!)
VAREJO_DB="$DADOS_DIR/varejo.sqlite" streamlit run dashboard/app.py --server.headless true > logs/dashboard.log 2>&1 & pids+=($!)

echo "Dashboard: http://localhost:8501   (logs em ./logs; Ctrl+C para parar)"
wait
