# Mapeamento de Fluxo no Varejo via Visão Computacional

Pipeline multicâmera que transforma as câmeras de CFTV de uma loja em **mapas de calor, trajetórias e
KPIs de permanência (dwell time) sobre a planta baixa**, e um sistema completo, loja → nuvem → dashboard,
para operar isso como produto.

Projeto de pós-graduação em Visão Computacional. Desenvolvido e validado com a cena sintética
`scene_071` do dataset [NVIDIA PhysicalAI-SmartSpaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces)
(MTMC Tracking 2024): uma loja simulada no Omniverse com 16 câmeras calibradas e gabarito de posição.

```
         LOJA (PC com placa NVIDIA)                                          NUVEM
┌───────────────────────────────────────────────────────────┐     ┌──────────────────────────────┐
│ NVR ──RTSP──► fontes ──► YOLO ──► projeção ──► fusão ──►  │     │ broker MQTT ──► ingestão     │
│ (câmeras)     (1 thread   (TensorRT  homográfica  multi-  │MQTT │                   │          │
│               por canal)  ou .pt)    na planta    câmera  │────►│                banco         │
│                                                     │     │ só  │                   │          │
│                         buffer local ◄── rastreamento     │meta-│              dashboard       │
│                         (SQLite)          no plano        │dados│  (mapa de calor, KPIs, zonas)│
└───────────────────────────────────────────────────────────┘     └──────────────────────────────┘
```

**Nenhuma imagem sai da loja**: só coordenadas anônimas na planta (`track_id, x, y`), alguns bytes
por pessoa por instante. Isso reduz o risco de privacidade (LGPD) e cabe em qualquer link de internet.

---

## Arquitetura v0.2: loja (Colab/GPU) → MQTT → backend → frontend

A partir da v0.2 o sistema está dividido em serviços (roteiro em [`docs/roadmap.md`](docs/roadmap.md)):

| Parte | Onde roda | O que faz | Pasta |
|---|---|---|---|
| **Servidor da loja** (`varejo-loja`) | Google Colab (GPU), PC ou Docker | lê os vídeos, roda o YOLO e publica as detecções por MQTT | [`servidor_loja/`](servidor_loja/) |
| **Broker MQTT** | EMQX Serverless (TLS) ou mosquitto/amqtt local | transporte | — |
| **Backend** (`varejo-backend`) | Cloud Run ou Docker | homografia, fusão, rastreamento, análises, Firestore e API | [`backend/`](backend/) |
| **Frontend** | Firebase Hosting | site React com login, painéis e configurações | [`frontend/`](frontend/) |

Teste local, sem GPU e sem nuvem:

```bash
docker compose up --build                 # broker + backend (:8080) + loja simulada
curl localhost:8080/api/lojas/demo_sintetica/ao-vivo
cd frontend && npm install && npm run dev   # site em http://localhost:5173 (modo local, sem login)
```

Na nuvem: o passo a passo está em [`deploy/README.md`](deploy/README.md) (Cloud Run, Firestore e
Firebase Auth). O servidor da loja no Colab usa o notebook
[`servidor_loja/colab.ipynb`](servidor_loja/colab.ipynb).

O Streamlit e a ingestão SQLite continuam disponíveis como legado (`docker compose --profile legado up`).

## Como funciona

| Etapa | O que faz | Código |
|---|---|---|
| **Fontes** | Lê os canais do NVR por RTSP (ao vivo, padrão "último frame", reconexão automática), as gravações do NVR (modo lote) ou arquivos `.mp4` | `fontes/` |
| **Sincronização** | Agrupa frames das câmeras do mesmo instante: por índice (arquivos) ou por horário de captura (RTSP) | `fontes/arquivos.py`, `fontes/ao_vivo.py` |
| **Detecção** | YOLO (classe pessoa) em lote para todas as câmeras; ponto dos pés = meio da base da caixa | `deteccao.py` |
| **Projeção** | Homografia imagem → piso (Z = 0) derivada de K·[R\|t] ou calibrada na loja; descarta pontos atrás do horizonte e pés cortados | `calibracao.py`, `geometria.py` |
| **Fusão** | Une detecções de câmeras diferentes a ≤ 1 m (sem unir duas pessoas da mesma câmera): **remove a contagem duplicada** | `geometria.py` |
| **Rastreamento** | IDs no plano da planta (metros), velocidade constante + algoritmo Húngaro; a pessoa mantém o ID ao passar de uma câmera para outra | `rastreamento.py` |
| **Envio** | MQTT QoS 1 com caixa de saída SQLite: se a internet cair, nada se perde | `publicador.py` |
| **Analytics** | Trânsito × permanência, mapa de calor em pessoa·s/m², KPIs gerais e por zona | `analytics.py` |

## Estrutura

```
├── src/varejo_cv/
│   ├── config.py            leitura do YAML (padrões + variáveis de ambiente)
│   ├── calibracao.py        K[R|t] → homografias; calibração por pontos para lojas reais
│   ├── fontes/              arquivos, RTSP ao vivo, adaptadores de NVR (Hikvision, Intelbras, genérico)
│   ├── deteccao.py          YOLO e detector simulado a partir do gabarito (demo sem GPU)
│   ├── geometria.py         projeção, fusão multicâmera, planta em vista de topo
│   ├── rastreamento.py      rastreador no plano
│   ├── pipeline.py          Processador: instante → pessoas na planta
│   ├── analytics.py         permanência, mapas de calor, KPIs, zonas
│   ├── ground_truth.py      leitura do GT e métricas de avaliação
│   ├── mensagens.py         formato das mensagens loja → nuvem
│   ├── publicador.py        MQTT com buffer local / JSONL
│   ├── armazenamento.py     banco da nuvem (SQLite WAL; esquema pronto para Postgres)
│   ├── sintetico.py         gera uma cena sintética no formato do dataset
│   └── servicos/            processador (loja) e ingestao (nuvem)
├── dashboard/app.py         Streamlit
├── simulador_nvr/           MediaMTX + publicação dos vídeos com URLs de NVR
├── configs/                 demo, scene_071 (arquivos e NVR), modelo de loja real
├── notebooks/               01 pipeline explicado passo a passo · 02 fine-tuning do YOLO
├── scripts/                 baixar a cena, calibrar câmera de loja, demo sem Docker
├── docker/ + docker-compose*.yml
└── tests/                   18 testes com cena sintética (sem GPU, sem dataset)
```

---

## Como rodar

### 1. Demonstração em 1 minuto (sem GPU e sem o dataset)

Gera uma cena sintética (4 câmeras, 8 pessoas) e usa um detector simulado a partir do gabarito,
para ver o sistema inteiro funcionando:

```bash
docker compose --profile legado up --build   # dashboard em http://localhost:8501
```

Sem Docker:

```bash
pip install -e ".[dashboard,dev]"
bash scripts/demo_sem_docker.sh      # sobe broker, ingestão, processador e dashboard
```

### 2. scene_071 com YOLO, lendo de um NVR simulado (PC com placa NVIDIA)

```bash
pip install -e ".[yolo]" huggingface_hub
huggingface-cli login                                  # o dataset exige aceitar a licença
python scripts/baixar_cena.py --destino dados/scene_071 \
    --cameras camera_0644 camera_0645 camera_0646 camera_0647

CONFIG=configs/scene_071_nvr.yaml VIDEOS_DIR=/dados/scene_071 \
docker compose -f docker-compose.yml -f docker-compose.gpu.yml --profile nvr up --build
```

O serviço `nvr` (MediaMTX) publica os vídeos em loop em `rtsp://nvr:8554/Streaming/Channels/101`,
`201`, ... exatamente como um NVR Hikvision. O processador lê por RTSP, ao vivo, sem saber que é
simulação. Para usar o modelo do fine-tuning: `MODELO_YOLO=/dados/modelos/best.pt`.

### 3. Modo lote, direto dos arquivos (o mais rápido; igual ao notebook)

```bash
varejo-ingestao --db dados/varejo.sqlite --mqtt-host localhost &
varejo-processador --config configs/scene_071_arquivos.yaml
streamlit run dashboard/app.py
```

Sem broker MQTT: `varejo-processador --config ... --saida jsonl` e depois
`varejo-ingestao --jsonl dados/saida_scene_071.jsonl`.

### Testes

```bash
pip install -e ".[dev]" && pytest
```

---

## Integração com a loja real (NVR + PC com GPU NVIDIA)

O processador conversa **só com o NVR**, nunca com as câmeras. O `configs/loja_exemplo.yaml` mostra
uma loja completa. Os pontos principais:

**Substream dedicado à análise.** Não altere o stream principal: ele é a gravação de segurança.
Configure no NVR o substream (ou o terceiro stream) em **1280×720, 10 fps, H.264, sem "smart codec"**
(H.264+/H.265+). Com isso, 16 câmeras decodificam na CPU com folga, e uma GPU de entrada roda o YOLO
para todas.

**URLs por fabricante** (`fontes/nvr.py`):

| | Ao vivo | Gravação (modo lote) |
|---|---|---|
| Hikvision | `/Streaming/Channels/{canal}01` (`02` = sub) | `/Streaming/tracks/{canal}01?starttime=...Z&endtime=...Z` |
| Intelbras/Dahua | `/cam/realmonitor?channel={canal}&subtype=0\|1` | `/cam/playback?channel=...&starttime=AAAA_MM_DD_hh_mm_ss&...` |
| Outros | `marca: generico` + `modelo_url` | – |

Os formatos de gravação variam com o firmware: confira no manual do modelo.

**Tempo real × lote noturno.** `fonte.tipo: nvr_ao_vivo` processa enquanto acontece (necessário para
alertas). `nvr_gravacao` baixa o trecho gravado do dia (`-c copy`, sem recomprimir) e processa de
madrugada, na velocidade máxima da GPU. Para mapa de calor e KPIs de layout, o lote é mais barato e
mais robusto.

**Relógio.** NVR e PC no mesmo servidor NTP, e o NVR sincronizando as câmeras. A fusão compara câmeras
no mesmo instante: com os relógios desalinhados, a mesma pessoa aparece em dois lugares e é contada duas vezes.

**Decodificação.** `decodificador: opencv` (CPU) basta para substreams. Com streams principais ou
muitas câmeras, use `ffmpeg_cuda` (NVDEC da placa; as GeForce não limitam o número de decodificações
simultâneas) e `docker-compose.gpu.yml`.

**Modelo.** Exporte o modelo para TensorRT **na própria máquina da loja**
(`yolo export model=best.pt format=engine half=True`): o `.engine` é específico da GPU e da versão do driver.

**Calibração de cada câmera.** Escolha ≥ 4 pontos no chão visíveis na câmera, meça suas coordenadas
na planta e rode:

```bash
python scripts/calibrar_homografia.py --cam-id entrada --config configs/loja_exemplo.yaml --canal 1 \
    --saida configs/calibracao/loja_centro_01        # modo interativo: clica e digita (x, y)
```

O script informa o erro de reprojeção e salva uma imagem com a grade de 1 m projetada no chão, para conferência.

**Operação.** Credenciais do NVR e do MQTT ficam só em variáveis de ambiente (`.env`, veja
`.env.example`). O PC só abre conexões de saída (MQTT com TLS); nenhuma porta fica aberta na loja.
Para funcionar sozinho: nobreak, BIOS ligando após queda de energia, `restart: unless-stopped`.

## Mensagens (loja → nuvem)

Tópico `varejo/{loja}/{tipo}`:

```jsonc
// instante: 1 por instante processado (2 Hz)
{"tipo": "instante", "loja": "scene_071", "sessao": 1764680000, "ts": 1764680123.5,
 "p": [[17, 12.41, 3.08, 2], [18, 4.9, 7.33, 1]],   // [track_id, x_m, y_m, n_câmeras]
 "n_det": 5, "cams": ["camera_0644", "..."], "lat_ms": 41.2}
// status: saúde do processador (fps, latência, câmeras conectadas/reconexões, buffer pendente)
// cena:   limites, zonas e planta reconstruída (mensagem retida, enviada ao iniciar)
```

## Resultados de validação

Medidos aqui com a cena sintética de teste (4 câmeras, 8 pessoas). Os números da `scene_071` real
devem ser gerados com os notebooks e com a Parte 9 do pipeline.

| Teste | Resultado |
|---|---|
| Contagem por instante sem fusão × com fusão (MAE) | > 0,3 → < 0,3 pessoas (`test_pipeline`) |
| Visitantes únicos (IDs) com detector simulado | 8 de 8, sem fragmentação |
| Cadeia completa RTSP → YOLO (CPU) → MQTT → banco | 4 câmeras/instante, 1 instante a cada 0,50 s, ~130 ms/instante |
| Câmera caindo no meio | Excluída enquanto está fora, reconecta sozinha em ~2,5 s |
| Broker fora do ar | 30/30 mensagens guardadas no buffer e entregues ao voltar |

## Próximos passos

- [ ] Rodar a `scene_071` completa (16 câmeras) e registrar latência × nº de câmeras na GPU
- [ ] Agregados por minuto no processador (menos mensagens para lojas com muita gente)
- [ ] Banco PostgreSQL/TimescaleDB na nuvem e autenticação no dashboard
- [ ] Integração com as vendas do PDV para a taxa de conversão
- [ ] Re-identificação por aparência para reduzir trocas de ID em multidões
