# VIZORA · Retail Intelligence

**Entenda o fluxo. Transforme o varejo.**

A VIZORA transforma as câmeras de CFTV que a loja já tem em **mapas de calor, trajetórias, tempo de
permanência e conversão de parada por zona**, desenhados sobre a planta baixa. O resultado é usado para
decidir layout, exposição e equipe com dados, não com palpite.

- **Site e painel:** https://vizora-7f1f8.web.app
- **Código:** https://github.com/micaelleos/Vizora

Projeto de pós-graduação em Visão Computacional, desenvolvido e validado com a `scene_071` do dataset
[NVIDIA PhysicalAI-SmartSpaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces)
(MTMC Tracking 2024): uma loja simulada no Omniverse com 16 câmeras calibradas e gabarito de posição.

---

## O produto

O contador da porta diz quantos entraram, mas não diz o que aconteceu lá dentro. A VIZORA responde
onde as pessoas passam, onde param, por quanto tempo e quais áreas convertem passagem em parada.

| Indicador | O que mede |
|---|---|
| **Pessoas agora** | pessoas simultâneas na área coberta pelas câmeras, ao vivo |
| **Visitantes únicos** | trajetos distintos no período |
| **Mapa de calor** | tempo acumulado por área (pessoa·s/m²), separado em trânsito e permanência |
| **Permanência média** | duração das paradas (abaixo de 0,3 m/s por 3 s ou mais; configurável) |
| **Conversão de parada por zona** | dos que passaram pela zona, quantos pararam |
| **Ocupação** | média e pico de pessoas ao longo do dia |

**Várias câmeras, uma contagem só.** Cada pessoa é projetada em metros na mesma planta, e o que câmeras
diferentes veem no mesmo lugar é unido numa pessoa só. A pessoa mantém o mesmo ID anônimo ao passar de
uma câmera para outra.

**Privacidade por arquitetura.** Não há reconhecimento facial nem identificação de pessoas. Os IDs são
temporários e recomeçam a cada sessão. As análises usam só posições anônimas na planta.

### Telas

| Rota | Tela |
|---|---|
| `/` · `/como-funciona` · `/recursos` · `/privacidade` · `/contato` | site comercial |
| `/app` | **Visão geral**: KPIs, mapa de calor, ocupação e zonas (15 min, 1 h, 6 h, 24 h) |
| `/app/ao-vivo` | pessoas e rastros na planta a cada segundo, com **Pausar/Retomar** a loja |
| `/app/zonas` | conversão de parada por zona e **editor de zonas**: desenhe, mova e redimensione caixas com o mouse, ou edite as coordenadas |
| `/app/sistema` | saúde do servidor da loja: estado, latência, fila, câmeras, CPU/RAM/GPU |
| `/app/cameras` | imagem de cada câmera, **upload da calibração** e ativar/desativar câmeras |
| `/app/configuracoes` | parâmetros da análise (fusão, limiares de parada etc.) |

O painel exige login (Google ou e-mail e senha), restrito a e-mails autorizados. O visual segue o design em
[`docs/design-frontend/`](docs/design-frontend/).

---

## Arquitetura (v0.2)

```
 Vídeos / NVR
      │
 ┌────▼──────────────────────┐  TLS 8883   ┌────────────────┐            ┌──────────────────────────────┐
 │ Servidor da loja          │ ──────────► │ Broker MQTT    │ ─────────► │ Backend (Cloud Run)          │
 │ (Colab GPU, PC ou Docker) │ deteccoes   │ EMQX           │            │ homografia · fusão ·         │
 │ fonte → YOLO              │ cena·status │ Serverless     │ ◄───────── │ rastreamento · análises      │
 └───────────────────────────┘ ◄── comando └────────────────┘  comando   │ FastAPI                      │
                                                                         └───────┬───────────▲──────────┘
                                                                                 │           │ /api (ID token)
                                                                          ┌──────▼─────┐ ┌───┴─────────────────┐
                                                                          │ Firestore  │ │ Site React (VIZORA) │
                                                                          └────────────┘ │ Firebase Hosting    │
                                                                                         └─────────────────────┘
```

| Parte | Onde roda | O que faz | Código |
|---|---|---|---|
| **Servidor da loja** (`varejo-loja`) | Google Colab (GPU), PC com NVIDIA ou Docker | lê os vídeos/NVR, roda o YOLO e publica as detecções (pés em pixels) | [`servidor_loja/`](servidor_loja/), `src/varejo_cv/loja/` |
| **Broker MQTT** | EMQX Serverless (TLS); amqtt/mosquitto no local | transporte; cada lado tem usuário próprio | — |
| **Backend** (`varejo-backend`) | Cloud Run, 1 instância fixa | projeção na planta, fusão, rastreamento, agregados por minuto, API | [`backend/`](backend/), `src/varejo_cv/backend/` |
| **Armazenamento** | Firestore (ou memória no local) | configuração da loja, calibrações, zonas, minutos agregados | `backend/repositorio.py` |
| **Frontend** | Firebase Hosting | site comercial + painel; fala **só** com a API do backend | [`frontend/`](frontend/) |

Todas as partes só abrem **conexões de saída**: nenhuma porta fica aberta na loja.

**Contrato MQTT v2** (`varejo/{loja}/{tipo}`; detalhes em
[`specs/001-backend-ingestao-loja/contracts/mqtt.md`](specs/001-backend-ingestao-loja/contracts/mqtt.md)):

| Tópico | Sentido | Conteúdo |
|---|---|---|
| `deteccoes` | loja → backend | por instante: `[cam_id, pé_x, pé_y, conf, pé_cortado]` de todas as câmeras |
| `cena` | loja → backend (retida) | resolução real e um JPEG reduzido por câmera, no início de cada sessão |
| `status` | loja → backend (5 s) | estado, latência, fila, fps por câmera, CPU/RAM/GPU |
| `conexao` | loja → backend (retida, Last Will) | `online` / `offline` |
| `comando` | backend → loja (retida) | pausar/retomar; retomar abre uma sessão nova |

### Como o pipeline funciona

| Etapa | Onde | O que faz | Código |
|---|---|---|---|
| **Fontes** | loja | arquivos `.mp4`, NVR ao vivo por RTSP (último frame, reconexão automática) ou gravações do NVR | `fontes/` |
| **Sincronização** | loja | agrupa frames das câmeras do mesmo instante (por índice ou por horário de captura) | `fontes/arquivos.py`, `fontes/ao_vivo.py` |
| **Detecção** | loja | YOLO (classe pessoa) em lote para todas as câmeras; ponto dos pés = meio da base da caixa | `deteccao.py` |
| **Projeção** | backend | homografia imagem → piso (Z = 0), reescalada para a resolução real; descarta pontos acima do horizonte e pés cortados | `calibracao.py`, `geometria.py` |
| **Fusão** | backend | une detecções de câmeras diferentes a ≤ 1 m (nunca duas da mesma câmera): **sem contagem duplicada** | `geometria.py` |
| **Rastreamento** | backend | IDs no plano da planta (metros), velocidade constante + algoritmo húngaro | `rastreamento.py` |
| **Análises** | backend | trânsito × permanência, mapa de calor, KPIs gerais e por zona | `backend/analise.py`, `analytics.py` |

---

## Como rodar

### Local, sem GPU e sem nuvem

Usa uma cena sintética (4 câmeras) e um detector simulado a partir do gabarito.

```bash
make local                                   # docker compose: broker + backend :8080 + loja simulada
cd frontend && npm install && npm run dev    # http://localhost:5173 (modo local, sem login)
```

Sem Docker:

```bash
pip install -e ".[backend,dev]"
python -m varejo_cv.sintetico dados/cena_sintetica --duracao 60
amqtt &
varejo-backend --config configs/backend_local.yaml &         # API :8080, memória, sem login
varejo-loja --config servidor_loja/config_exemplo.yaml &     # loja simulada
cd frontend && npm install && npm run dev
```

### Servidor da loja no Google Colab (YOLO em GPU)

Abra [`servidor_loja/colab.ipynb`](servidor_loja/colab.ipynb) no Colab com GPU T4:

1. Crie os segredos `MQTT_HOST`, `MQTT_USUARIO` e `MQTT_SENHA` (usuário **da loja** no EMQX).
2. Coloque os vídeos no Drive, uma pasta por câmera: `MyDrive/varejo/videos/camera_0644/video.mp4`.
   A célula 6 baixa a `scene_071` (requer `HF_TOKEN` e aceitar a licença do dataset).
3. Em **Parâmetros**, escolha a loja, o modelo (`yolo11s.pt` ou o caminho de um `.pt` próprio no Drive)
   e o FPS. Execute tudo. Uma câmera cujo vídeo não abre é ignorada, e as outras seguem.

Pelo painel dá para pausar e retomar a loja.

### Calibração das câmeras

Sem calibração, o backend recebe as detecções mas não consegue projetá-las na planta. Envie o JSON de
cada câmera na tela **Câmeras**. Os formatos aceitos são:

- o arquivo da cena NVIDIA `calibration_2025_format.json` (com `sensors`; serve para todas as câmeras);
- a homografia (`H_img2piso`) gerada para uma loja real por `scripts/calibrar_homografia.py`, a partir de
  4 ou mais pontos do chão medidos na planta.

Também é possível embutir uma calibração inicial no backend com `CALIBRACAO_ARQUIVO` em `deploy/env`.

### Nuvem (Cloud Run + Firestore + Firebase Hosting)

O passo a passo completo está em [`deploy/README.md`](deploy/README.md). Com `deploy/env` preenchido:

```bash
make primeiro-deploy     # segredos, permissões, backend e site
make deploy-backend      # só o backend
make deploy-frontend     # só o site
make pausar-backend      # min-instances 0 (para de cobrar a instância fixa)
make logs-backend
```

### Testes

```bash
pip install -e ".[dev]" && pytest    # sem GPU, sem dataset, sem broker
make testes                          # pytest + build do site (tsc + vite)
```

---

## Estrutura

```
├── src/varejo_cv/
│   ├── loja/                servidor da loja (fonte → YOLO → MQTT v2, status, comando)
│   ├── backend/             assinante MQTT, estado por loja, análises, repositório, API FastAPI
│   ├── fontes/              arquivos, RTSP ao vivo, gravações e URLs de NVR (Hikvision, Intelbras/Dahua)
│   ├── calibracao.py        K[R|t] → homografias; formatos de calibração; validação
│   ├── deteccao.py          YOLO e detector simulado a partir do gabarito (demo sem GPU)
│   ├── geometria.py         projeção, fusão multicâmera, planta em vista de topo
│   ├── rastreamento.py      rastreador no plano
│   ├── pipeline.py          Processador: instante → pessoas na planta
│   ├── analytics.py         permanência, mapas de calor, KPIs, zonas
│   ├── mensagens.py         contratos MQTT (v1 legado e v2)
│   ├── publicador.py        MQTT com caixa de saída SQLite / JSONL
│   └── sintetico.py         gera uma cena sintética no formato do dataset
├── servidor_loja/           notebook do Colab, Dockerfile e config de exemplo da loja
├── backend/                 Dockerfile do backend
├── frontend/                site React + TypeScript (Vite), Firebase Hosting
├── deploy/                  Cloud Run, segredos e passo a passo
├── configs/                 backend local/nuvem, scene_071, loja de exemplo
├── docs/                    roadmap e design do frontend
├── specs/                   especificação, plano e contratos da v0.2
├── notebooks/               01 pipeline explicado passo a passo · 02 fine-tuning do YOLO
├── scripts/                 baixar a cena, calibrar câmera de loja, demo sem Docker
├── dashboard/ + servicos/   legado v0.1 (Streamlit + ingestão SQLite)
└── tests/                   testes com cena sintética (sem GPU, sem dataset)
```

---

## Loja real (NVR + PC com GPU NVIDIA)

O servidor da loja conversa **só com o NVR**, nunca com as câmeras. O `configs/loja_exemplo.yaml` mostra
uma loja completa.

- **Substream para análise.** Não altere o stream principal, que é a gravação de segurança. Use o
  substream em **1280×720, 10 fps, H.264, sem "smart codec"** (H.264+/H.265+).
- **URLs por fabricante** (`fontes/nvr.py`): Hikvision `/Streaming/Channels/{canal}01` (`02` = sub);
  Intelbras/Dahua `/cam/realmonitor?channel={canal}&subtype=0|1`; outros com `marca: generico` + `modelo_url`.
- **Tempo real × lote noturno.** `nvr_ao_vivo` processa enquanto acontece; `nvr_gravacao` baixa as
  gravações do dia (`-c copy`) e processa de madrugada, mais barato para layout e permanência.
- **Relógio.** NVR e PC no mesmo NTP: a fusão compara câmeras no mesmo instante, e relógios
  desalinhados contam a mesma pessoa duas vezes.
- **Modelo.** Exporte para TensorRT **na própria máquina** (`yolo export model=best.pt format=engine half=True`):
  o `.engine` é específico da GPU e do driver.
- **Operação.** Credenciais só em variáveis de ambiente (`.env`); conexões só de saída (MQTT com TLS);
  se a internet cair, a caixa de saída local guarda as mensagens e envia depois.

## Legado (v0.1)

Na v0.1 tudo rodava na loja (detecção, projeção, fusão e rastreamento) e a nuvem só ingeria pessoas
na planta num SQLite, com um dashboard Streamlit. Continua disponível:

```bash
docker compose --profile legado up --build          # dashboard em http://localhost:8501
pip install -e ".[dashboard,dev]" && bash scripts/demo_sem_docker.sh
```

## Resultados de validação

Com a cena sintética de teste (4 câmeras, 8 pessoas):

| Teste | Resultado |
|---|---|
| Contagem por instante sem fusão × com fusão (MAE) | > 0,3 → < 0,3 pessoas |
| Visitantes únicos (IDs) com detector simulado | 8 de 8, sem fragmentação |
| Cadeia RTSP → YOLO (CPU) → MQTT → banco | 4 câmeras/instante, 1 instante a cada 0,50 s, ~130 ms/instante |
| Câmera caindo no meio | excluída enquanto está fora; reconecta sozinha em ~2,5 s |
| Broker fora do ar | 30/30 mensagens guardadas no buffer e entregues ao voltar |

## Próximos passos

- [ ] Medir latência × nº de câmeras na `scene_071` completa (16 câmeras) em GPU
- [ ] Integração com as vendas do PDV para conversão em compra
- [ ] Alertas de fila na zona dos caixas
- [ ] Re-identificação por aparência para reduzir trocas de ID em multidões
