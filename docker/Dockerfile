FROM python:3.11-slim

# ffmpeg: leitura RTSP/gravações do NVR e simulador; libgl/glib: OpenCV completo exigido pelo ultralytics
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
# EXTRAS=dashboard,nvr        → imagem leve (ingestão, dashboard, simulador)
# EXTRAS=yolo,nvr             → processador com YOLO (PyTorch com CUDA embutido)
ARG EXTRAS=dashboard,nvr
RUN pip install --no-cache-dir -e ".[${EXTRAS}]"

COPY dashboard ./dashboard
COPY simulador_nvr ./simulador_nvr
COPY scripts ./scripts
COPY configs ./configs

ENV DADOS_DIR=/dados PYTHONUNBUFFERED=1
