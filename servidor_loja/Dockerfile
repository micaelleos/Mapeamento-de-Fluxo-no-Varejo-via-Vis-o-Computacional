# Servidor da loja (vídeos → detector → MQTT). Contexto de build: raiz do repositório.
#   docker build -f servidor_loja/Dockerfile -t varejo-loja .
#   GPU: docker run --gpus all ... (PyTorch do ultralytics já traz CUDA)
FROM python:3.11-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
# EXTRAS=loja → YOLO (ultralytics/PyTorch, imagem grande). EXTRAS="" → só detector simulado (demo leve).
ARG EXTRAS=loja
RUN pip install --no-cache-dir -e ".${EXTRAS:+[$EXTRAS]}"
COPY servidor_loja ./servidor_loja
COPY configs ./configs
ENV DADOS_DIR=/dados PYTHONUNBUFFERED=1
CMD ["sh", "-c", "varejo-loja --config ${CONFIG:-servidor_loja/config_exemplo.yaml}"]
