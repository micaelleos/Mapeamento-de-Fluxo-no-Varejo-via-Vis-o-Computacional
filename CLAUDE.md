# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Multi-camera retail foot-traffic mapping: CCTV/NVR streams → YOLO person detection → homography projection onto the floor plan → cross-camera fusion → tracking in plan coordinates → MQTT → cloud ingestion (SQLite) → Streamlit dashboard (heatmaps, dwell time, per-zone KPIs). Developed against the NVIDIA PhysicalAI-SmartSpaces `scene_071` dataset (16 calibrated cameras + ground truth).

**The codebase, identifiers, comments, configs and docs are in Portuguese** (`fonte`, `instante`, `rastreamento`, `loja`, `planta`, …). Keep new code consistent with that.

## Commands

```bash
pip install -e ".[dev]"                       # core + tests (extras: yolo, dashboard, nvr, dev)
pytest                                        # all tests (no GPU, no dataset needed)
pytest tests/test_geometria.py::test_rastreador_mantem_ids   # single test

# Full demo without Docker (amqtt broker + ingestão + processador + dashboard on :8501)
pip install -e ".[dashboard,dev]" && bash scripts/demo_sem_docker.sh
# Full legacy demo with Docker (Streamlit)
docker compose --profile legado up --build

# Generate the synthetic scene used by the demo config
python -m varejo_cv.sintetico dados/cena_sintetica --duracao 60

# New split architecture (v0.2): store publishes detections, backend projects/tracks/serves API
pip install -e ".[backend,dev]"
varejo-backend --config configs/backend_local.yaml            # API :8080, in-memory storage, auth off
varejo-loja --config servidor_loja/config_exemplo.yaml        # store server (DetectorGT by default)
docker compose up --build                                     # mqtt + backend + loja (legacy: --profile legado)
cd frontend && npm install && npm run dev                     # React site :5173 (no Firebase env = local mode, no login)
npm run build                                                 # tsc --noEmit + vite build (the only frontend check)
make ajuda                                                    # deploy targets (deploy/env): primeiro-deploy, deploy, deploy-backend, deploy-frontend

# Services (console scripts from pyproject)
varejo-processador --config configs/demo_sintetica.yaml [--saida jsonl] [--mqtt-host H] [--max-instantes N]
varejo-ingestao --db dados/varejo.sqlite --mqtt-host localhost    # or --jsonl <file> to import offline output
VAREJO_DB=dados/varejo.sqlite streamlit run dashboard/app.py
```

No linter/formatter is configured.

## Architecture

**v0.2 split (current)** — roadmap in `docs/roadmap.md`, spec/plan/contracts in `specs/001-backend-ingestao-loja/`:
- `loja/servico.py` (`ServidorLoja`, runs on Colab/GPU): source → detector → MQTT contract v2 (`mensagens.py`: `deteccoes`, retained `cena` with one JPEG per camera, `status` every 5 s, `conexao` with Last Will; subscribes retained `comando` — pause ends the session, resume opens a NEW session with `ts0=now`).
- `backend/` (Cloud Run, exactly 1 instance): `assinante.py` routes MQTT to `estado.EstadoLoja` (per store: dedupe by `(sessao, ts)`, `Processador(sem_detector=True).preparar_cena/processar_deteccoes`, live state, per-minute buffer → `repositorio` (`RepositorioMemoria` | `RepositorioFirestore`, flattened arrays because Firestore rejects nested arrays), status/online with 15 s timeout); `analise.py` reproduces the Streamlit KPI sequence (parity test); `api.py` FastAPI with Firebase ID-token auth (`auth.modo: desligado` only allowed with memory storage).
- `frontend/` (Vite + React + TS, VIZORA design from `docs/design-frontend/`): talks ONLY to the backend API (incl. `GET/PUT /config`, `GET /imagens`); never to Firestore (`firestore.rules` deny all). Firebase Auth only when `VITE_FIREBASE_API_KEY` is set. `PlantaCanvas` draws plan/heatmap/zones/people in meters; row 0 = y min (y grows downward), same as the backend images.
- Cloud: `servidor_loja/colab.ipynb` (Drive → YOLO GPU → EMQX, creds from Colab Secrets) and `deploy/cloud_run.sh` + `deploy/README.md` (Cloud Run min=max=1, `--no-cpu-throttling`, Secret Manager).
- Config keys: `loja_servidor.*`, `backend.*`, `armazenamento`, `auth`, `api` in `PADRAO` (`loja` is the store id string, not a section).

**Legacy (v0.1, still supported)** — everything at the store:

Two deployable sides, connected only by metadata messages (no images leave the store):

**Store side — `servicos/processador.py`** (`executar`): `criar_fonte(cfg)` yields `Instante` objects (synchronized frames from all cameras, `fontes/base.py`) → `Processador` (`pipeline.py`) → `Publicador`.
- `Processador.preparar()` runs once on the first instant: rescales calibrations to the actual frame resolution (`CameraCalib.escalar_para`, needed for substreams), resolves plan limits (explicit list, from ground truth, or from camera field of view), zones (`"auto"` = 3×2 grid), and renders a top-view floor plan image. This is published as the retained `cena` message.
- `Processador.processar()`: `deteccao.py` (YOLO, or `DetectorGT` which simulates detections from ground truth — used by demo and tests) → `geometria.projetar_deteccoes` (feet point through `H_img2piso`, drops points above horizon / cut-off feet) → `geometria.fundir_multicamera` (merges detections from *different* cameras within `fusao.dist_m`; never merges two from the same camera) → `rastreamento.RastreadorPlanta` (constant velocity + Hungarian, in meters, so IDs survive camera handoffs).
- Sources (`fontes/`): `arquivos` (one thread per camera, sync by frame index; `tempo_real`/`repetir` for demos), `nvr_ao_vivo` (one RTSP reader thread per channel, latest-frame, auto-reconnect, sync by capture timestamp), `nvr_gravacao` (downloads recordings with ffmpeg `-c copy`, then processes as files). NVR vendor URL builders live in `fontes/nvr.py` (Hikvision, Intelbras/Dahua, generic template).
- `publicador.py`: `PublicadorMQTT` (QoS 1) backed by `CaixaDeSaida`, a SQLite outbox that keeps messages while the broker is down; `PublicadorJSONL` for offline runs.

**Cloud side — `servicos/ingestao.py`** subscribes to `varejo/{loja}/{instante|status|cena}` (format in `mensagens.py`) and writes to `armazenamento.Banco` (SQLite WAL, Postgres-ready schema). `dashboard/app.py` reads that DB and computes analytics via `analytics.py` (transit vs. dwell classification by speed, heatmaps in person·s/m², KPIs per zone).

**Config** (`config.py`): YAML files in `configs/` are deep-merged over the `PADRAO` dict, then `${VAR}` / `${VAR:-default}` env vars are expanded (credentials must stay in env / `.env`, never in YAML), `{loja}` is formatted into buffer/jsonl paths, and camera IDs are normalized to `camera_NNNN` (`calibracao.normalizar_cam_id`). Check `PADRAO` for every available key.

**Calibration** (`calibracao.py`): two formats — `nvidia` (dataset `calibration_2025_format.json` with K and [R|t], homography derived for Z=0) and `homografias` (one JSON per camera with `H_img2piso`, produced for real stores by `scripts/calibrar_homografia.py` from ≥4 clicked floor points).

## Testing notes

`tests/conftest.py` generates a small synthetic scene once per session (`sintetico.gerar_cena`, 4 cameras, 6 people, `h264=False`) and a `cfg_base` fixture using `DetectorGT` + JSONL output, so tests run end-to-end without GPU, dataset, or broker. `test_pipeline.py::test_servico_ponta_a_ponta_jsonl_banco_kpis` covers processador → JSONL → Banco → KPIs.

## Operational constraints worth preserving

- Fusion compares cameras at the same instant: NVR/PC clocks must be NTP-synced, otherwise people are double-counted.
- TensorRT `.engine` models are GPU/driver-specific — export on the store machine. `decodificador: ffmpeg_cuda` + `docker-compose.gpu.yml` for NVDEC decoding.
- The `nvr` docker-compose profile runs MediaMTX + `simulador_nvr/publicar_videos.py` to emulate a Hikvision NVR (`rtsp://nvr:8554/Streaming/Channels/101`, …) for `configs/scene_071_nvr.yaml`.
