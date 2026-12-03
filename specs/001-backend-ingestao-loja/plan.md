# Implementation Plan: Servidor da loja publicando detecções e backend que processa e serve os dados

**Branch**: `001-backend-ingestao-loja` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-backend-ingestao-loja/spec.md`

## Summary

A feature divide o pipeline atual em dois serviços ligados por MQTT (EMQX):

- **Servidor da loja** (`varejo-loja`): lê os vídeos, roda o detector e publica as detecções por
  instante. Também publica a cena da sessão, o status a cada 5 s e a conexão (com Last Will), e
  obedece aos comandos pausar e retomar.
- **Backend** (`varejo-backend`): assina esses tópicos e faz projeção homográfica, fusão e
  rastreamento, reaproveitando o `Processador` dividido. Mantém o estado ao vivo e o status em
  memória, grava o histórico por minuto no Firestore e expõe uma API FastAPI autenticada pelo
  Firebase com:
  - ao vivo;
  - status;
  - análise por período (com o `analytics.py` atual);
  - pausar/retomar;
  - upload de calibração.

Tudo roda localmente com armazenamento em memória e DetectorGT, sem nuvem nem GPU.

## Technical Context

**Language/Version**: Python ≥ 3.10 (imagens Docker em 3.11)

**Primary Dependencies**:
- já existentes: numpy, pandas, scipy, opencv-headless, paho-mqtt 2.x;
- `backend`: FastAPI, uvicorn, firebase-admin, python-multipart;
- `loja`: ultralytics (só com YOLO), psutil, nvidia-ml-py (opcional).

**Storage**: Firestore (`RepositorioFirestore`), ou `RepositorioMemoria` nos testes e no ambiente
local. Na loja, a `CaixaDeSaida` SQLite existente.

**Testing**: pytest. Cena sintética do `conftest.py`, `fastapi.testclient` (httpx) e assinante testado
com mensagens injetadas, sem broker. Um teste de integração opcional usa o broker `amqtt` em
processo.

**Target Platform**:
- loja: Google Colab (GPU) ou qualquer Linux com Python;
- backend: contêiner Linux (Cloud Run com 1 instância fixa, no dia 3);
- local: docker compose.

**Project Type**: dois serviços (publicador e web service) sobre uma biblioteca compartilhada
(`varejo_cv`).

**Performance Goals**:
- ao vivo com atraso ≤ 5 s (SC-001);
- backend processa ≥ 20 instantes/s (4 câmeras), folga de 4× sobre 5 fps;
- análise de 24 h ≤ 10 s, e ≤ 1 s com cache (SC-007).

**Constraints**:
- cota gratuita do Firestore (≈ 1.440 gravações/dia/loja);
- cota do EMQX grátis: tráfego mensal e mensagem `cena` ≤ ~250 KB;
- só conexões de saída da loja;
- credenciais só em env, Secret Manager ou Colab Secrets.

**Scale/Scope**: 1 loja na demo (dados separados por loja), 4 a 16 câmeras, ~10 pessoas simultâneas,
1 instância de backend.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio (v2.0.0) | Avaliação | Status |
|---|---|---|
| I. Simplicidade de MVP | Dois serviços porque a arquitetura foi pedida (Colab + backend), e o código fica num pacote só. Sem filas extras, sem ORM, sem API Gateway. `Repositorio` com 2 implementações é o mínimo para testar sem nuvem. Perda de até 60 s no crash aceita e documentada. | ✅ |
| II. A demo roda em qualquer máquina | `RepositorioMemoria` + auth desligada + DetectorGT + mosquitto/amqtt local. `pytest` sem GPU, dataset ou nuvem (FR-020). Dependências pesadas em extras. | ✅ |
| III. A planta em metros é a referência | Projeção, fusão (nunca duas da mesma câmera) e rastreamento em metros, no backend, com as funções atuais. Pés cortados e pontos acima do horizonte descartados. Teste compara com o gabarito. | ✅ |
| IV. Privacidade com bom senso | JPEG por câmera sai da loja só para montar a planta (permitido). Sem identificação de pessoas. Credenciais em env, Secret Manager ou Colab Secrets (FR-021). Auth desligada só com armazenamento em memória. | ✅ |
| Restrições técnicas | Código em português; padrões novos em `PADRAO`/YAML; formato de mensagem versionado (`v: 2`), mantendo o legado v1. | ✅ |

**Re-check pós-design**: sem violações. Os contratos, o data model e o quickstart mantêm os itens
acima. A tabela de Complexity Tracking fica vazia.

## Project Structure

### Documentation (this feature)

```text
specs/001-backend-ingestao-loja/
├── plan.md              # este arquivo
├── research.md          # decisões R1–R13
├── data-model.md        # Firestore, memória, transições de estado
├── quickstart.md        # roteiro de validação
├── contracts/
│   ├── mqtt.md          # tópicos e payloads loja ⇄ backend
│   └── api.md           # endpoints HTTP
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
src/varejo_cv/
├── pipeline.py            # MUDA: preparar_cena() + processar_deteccoes(); preparar/processar delegam
├── mensagens.py           # MUDA: v2 — msg_deteccoes, msg_cena_loja, msg_status_loja, msg_comando, decodificadores
├── publicador.py          # MUDA: PublicadorMQTT com ultima_vontade e assinar()
├── calibracao.py          # MUDA: carregadores aceitam dict; validar_calibracao()
├── config.py              # MUDA: PADRAO ganha seções loja.*, backend.*, armazenamento, auth, api
├── servicos/ingestao.py   # MUDA: assinar_mqtt com tls; base reaproveitada pelo backend
├── loja/                  # NOVO: servidor da loja
│   ├── __init__.py
│   ├── servico.py         # laço: comando → sessão (fonte → detector → publica) → status
│   └── recursos.py        # psutil + nvidia-ml-py (opcional)
└── backend/               # NOVO
    ├── __init__.py
    ├── estado.py          # EstadoLoja: sessão, dedupe, Processador, ao vivo, buffer de minuto, status
    ├── assinante.py       # cliente MQTT → EstadoLoja; publica comando
    ├── repositorio.py     # Repositorio (Protocol), RepositorioMemoria, RepositorioFirestore
    ├── analise.py         # minutos → DataFrames → analytics (paridade com o Streamlit)
    ├── api.py             # FastAPI: rotas, auth Firebase, CORS, lifespan inicia o assinante
    └── main.py            # varejo-backend (uvicorn)

servidor_loja/             # NOVO: implantação da loja
├── Dockerfile             # imagem para rodar local/VM (EXTRAS=loja)
├── config_exemplo.yaml    # demo_sintetica + DetectorGT; comentários para YOLO e EMQX
└── README.md              # como rodar local, com Docker e (dia 3) no Colab

backend/                   # NOVO: implantação do backend
├── Dockerfile             # EXTRAS=backend; CMD varejo-backend
└── README.md

configs/
├── backend_local.yaml     # NOVO: memoria + auth desligada + mqtt localhost
└── backend_nuvem.yaml     # NOVO: firestore + firebase + EMQX via ${MQTT_*}

docker-compose.yml         # MUDA: serviços backend + loja; antigos no perfil "legado"
pyproject.toml             # MUDA: extras loja/backend, httpx no dev, scripts varejo-loja/varejo-backend

tests/
├── test_pipeline_dividido.py   # processar(instante) == processar_deteccoes(detector(instante))
├── test_mensagens_v2.py        # ida e volta dos payloads; tamanho da cena
├── test_backend_estado.py      # dedupe, sessão nova, fila pré-cena, câmera inativa/sem calibração, offline
├── test_backend_analise.py     # paridade com o Streamlit (SC-005), período vazio, zonas alteradas
├── test_backend_api.py         # TestClient: 401, ao-vivo, status, simulacao, calibracao 200/422
└── test_loja_servico.py        # loja com publicador falso: pausa/retoma/sessão nova, status, Last Will
```

**Structure Decision**: biblioteca única `varejo_cv` com os subpacotes `loja/` e `backend/` (veja
research R1). As pastas de implantação `servidor_loja/` e `backend/` ficam na raiz, com Dockerfile e
README, atendendo o pedido de "pasta organizada com Docker". O `frontend/` e o `colab.ipynb` ficam
para as features seguintes (dias 3 a 6 do roadmap).

## Complexity Tracking

Nenhuma violação da constituição a justificar.
