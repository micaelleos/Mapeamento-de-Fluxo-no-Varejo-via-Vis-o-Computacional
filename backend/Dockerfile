# Backend (assinante MQTT + API). Contexto de build: raiz do repositório.
#   docker build -f backend/Dockerfile -t varejo-backend .
# Cloud Run: 1 instância fixa e CPU sempre alocada (a assinatura MQTT e o rastreador vivem em memória):
#   gcloud run deploy varejo-backend --min-instances=1 --max-instances=1 --no-cpu-throttling ...
FROM python:3.11-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[backend]"
COPY configs ./configs
ENV DADOS_DIR=/dados PYTHONUNBUFFERED=1 PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "varejo-backend --config ${CONFIG:-configs/backend_local.yaml}"]
