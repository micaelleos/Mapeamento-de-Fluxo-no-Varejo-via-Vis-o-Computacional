# Roadmap de features: loja no Colab → MQTT → backend → frontend React (MVP)

Prazo: ~1 semana. Visão ao vivo + histórico. Segue a constituição v2.0.0
(`.specify/memory/constitution.md`): simplicidade, demo sem GPU, imagens podem ir ao dashboard.

Hoje tudo roda "na loja": YOLO, homografia, fusão e rastreamento, depois MQTT, SQLite e Streamlit.
O alvo divide o sistema em três partes:

- **Servidor da loja no Google Colab:** lê os vídeos do Google Drive, roda **só o YOLO** em GPU e
  publica as detecções num broker MQTT.
- **Backend:** assina o broker e faz homografia, fusão, rastreamento e análises. Também guarda os
  dados no Firestore e serve a API.
- **Frontend React no Firebase:** autenticação, telas de análise, configuração e monitoramento.
  Substitui o Streamlit.

## 1. Arquitetura alvo

```
 Google Drive (vídeos)
        │ drive.mount + cópia para /content
 ┌──────▼──────────────────┐   publica (TLS 8883)    ┌──────────────────────┐
 │ servidor_loja (Colab)   │ ──────────────────────► │  Broker MQTT         │
 │ fonte arquivos → YOLO   │  deteccoes·status·cena  │  gerenciado (grátis) │
 │ (GPU do Colab)          │ ◄────────────────────── │  EMQX Serverless     │
 └─────────────────────────┘   assina: comando       └──────────┬───────────┘
                                                     assina ▲   │ publica: comando
                                                            │   ▼
                                              ┌──────────────────────────────────┐
                                              │ backend (Cloud Run, 1 instância) │
                                              │ assinante MQTT + FastAPI         │
                                              │ homografia·fusão·rastreamento    │
                                              │ estado ao vivo em memória        │
                                              └───────┬──────────────▲───────────┘
                                                      │ Admin SDK    │ /api/* (ID token)
                                               ┌──────▼──────┐   ┌───┴──────────────┐
                                               │  Firestore  │◄─►│ React (Vite)     │
                                               └─────────────┘SDK│ Firebase Hosting │
                                                                 │ + Auth           │
                                                                 └──────────────────┘
```

Todo mundo só faz **conexões de saída**: o Colab e o backend conectam no broker, e o site conecta
no backend e no Firestore. Nenhum túnel é necessário.

## 2. Decisões

**Broker MQTT gerenciado, não dentro do Colab.**
- O Colab não aceita conexões de entrada: hospedar o broker lá exigiria um túnel TCP, que é instável
  e, no ngrok, pago.
- O broker morreria junto com a sessão do Colab e levaria as mensagens retidas.
- **Escolhido: EMQX Serverless** (plano gratuito, MQTT sobre TLS na porta 8883).
- Cada lado tem o próprio usuário e senha no broker (`colab`, `backend`).
- O código atual já suporta o broker gerenciado: `PublicadorMQTT` + `CaixaDeSaida`
  (`src/varejo_cv/publicador.py`) e a assinatura em `servicos/ingestao.py`.

**Vídeos no Google Drive, sem bucket.**
- O notebook monta o Drive e **copia os vídeos para `/content`** no início. Ler direto do Drive
  trava a decodificação.
- O mapeamento câmera → arquivo de vídeo fica num YAML na mesma pasta do Drive. É a configuração
  local do "equipamento da loja".

**Homografia, fusão e rastreamento no backend; o Colab só detecta.**
- A calibração é enviada pelo site e fica no backend. Com a geometria lá, o upload vale na hora e
  não precisa chegar ao Colab.
- O Colab fica descartável: se cair ou for trocado por outra máquina, nenhuma configuração se perde.
- Projeção, fusão, rastreamento e análises ficam juntos, e o `pytest` testa tudo sem Colab.
- O custo de processamento é desprezível (numpy). Só o YOLO precisa de GPU.
- O custo de implementação é cerca de meio dia: separar `Processador.processar` em duas partes
  (veja a seção 4).

**Precisa de banco no backend? Sim, o Firestore.**
- O Cloud Run é efêmero: sem banco, o histórico se perde a cada reinício.
- As configurações editadas no site precisam persistir.
- O Firestore já se integra com Firebase Auth e Hosting.

Para caber no plano gratuito (20 mil gravações por dia):
- **Não gravar por instante.** O backend grava **1 documento por minuto** (1.440 por dia).
- O estado "ao vivo" fica só na memória do backend.

**API embutida no backend ou separada? Embutida (mesmo processo, mesma imagem).**
- As telas "ao vivo" e "status" leem o estado em memória do assinante MQTT.
- O histórico reaproveita o `analytics.py` (Python) sem reescrever nada em JavaScript.
- Um deploy só. Separar só faria sentido para escalar, o que está fora do escopo.

**Backend com conexão MQTT permanente.**
- Cloud Run com `--min-instances=1 --max-instances=1 --no-cpu-throttling`, para manter a assinatura
  e o rastreador vivos.
- Se o backend reiniciar, ele reconecta (sessão persistente com QoS 1) e o rastreador recomeça.
  Isso é aceitável no MVP.

**Divisão de leitura do frontend:**
- **Config, zonas e planta:** lê e escreve direto no Firestore pelo SDK, com regras
  `request.auth != null`. Não há CRUD para escrever. O backend escuta as mudanças com `on_snapshot`.
- **Ao vivo, status, análises, upload de calibração e pausar/retomar:** usa a API do backend com o
  ID token do Firebase.

**Pausar e retomar a simulação pelo site.**
- O site **não consegue abrir uma sessão do Colab**, porque não há API para isso. "Ligar de
  verdade" é abrir o notebook e executar as células.
- Com o notebook rodando, o botão chama `POST /api/lojas/{loja}/simulacao {ligada}`. O backend
  grava no Firestore e publica `varejo/{loja}/comando` **retido**.
- O Colab assina `comando`. Ao iniciar, ele lê o último comando retido e respeita: se estiver
  pausado, espera.

**Monitoramento do servidor da loja pelo site.**
- O Colab publica `varejo/{loja}/status` a cada 5 s, mesmo pausado. A mensagem estende o
  `msg_status` atual e leva:
  - estado: pausada, preparando, processando ou erro;
  - último erro;
  - uptime, versão e modelo YOLO;
  - fps processado, latência média e p95 do YOLO;
  - por câmera: fps e frames lidos;
  - mensagens pendentes na `CaixaDeSaida`;
  - GPU (nome, uso, memória), CPU e RAM.
- **Last Will do MQTT:** ao conectar, o Colab registra `varejo/{loja}/conexao = "offline"` retido e
  publica `"online"` retido. Se a sessão do Colab cair, o broker avisa a queda na hora.
- O backend também marca offline se não chegar `status` há mais de 15 s, para o caso de o processo
  travar sem desconectar.
- O backend guarda o último status e ~15 min de histórico em memória. A cada 60 s grava um resumo
  em `lojas/{loja}.status_loja`, para sobreviver a um reinício.
- Fora do MVP: alertas por e-mail ou push.

**Upload da calibração de cada câmera.**
- O site envia por `POST /api/lojas/{loja}/cameras/{cam_id}/calibracao`.
- O backend valida com o `calibracao.py` existente. Aceita o formato `homografias` (gerado por
  `scripts/calibrar_homografia.py`) ou o JSON `nvidia`, do qual extrai a câmera indicada.
- A calibração validada vai para `lojas/{loja}.cameras.{cam_id}.calibracao`. É um JSON pequeno,
  então não é preciso configurar o Firebase Storage.
- O backend recarrega as calibrações e refaz o `preparar()`: limites e planta.
- A lista de câmeras vem da mensagem `cena` do Colab. No site, cada câmera pode ser marcada como
  ativa ou inativa; câmeras inativas são ignoradas na fusão.

**Autenticação e segredos.**
- **Frontend:** Firebase Auth com e-mail e senha, sem cadastro aberto (usuários criados no console).
- **Backend:** valida o ID token com `firebase-admin`.
- **Broker:** usuário e senha por cliente.
  - No Colab ficam no **Colab Secrets**, nunca no notebook.
  - No backend ficam no **Secret Manager**.

## 3. Estrutura de pastas

```
src/varejo_cv/        núcleo compartilhado (existente; Processador dividido)
servidor_loja/        config_exemplo.yaml, Dockerfile (uso local), README.md   (código: src/varejo_cv/loja/)
  colab.ipynb         monta o Drive, instala, lê os Secrets, roda o ServidorLoja na GPU
backend/              Dockerfile, README.md → Cloud Run                          (código: src/varejo_cv/backend/)
deploy/               cloud_run.sh, README.md (Firebase, Firestore, segredos, permissões)
frontend/             Vite + React + TS, firebase.json, firestore.rules  → Firebase Hosting
docs/roadmap.md
```

- O `servidor_loja` é um script Python que o Colab instala com `pip install -e ".[loja]"`. O
  Dockerfile serve para rodar localmente ou numa VM no futuro.
- Extras novos em `pyproject.toml`:
  - `loja` = yolo + paho-mqtt + psutil;
  - `backend` = fastapi, uvicorn, paho-mqtt, firebase-admin.
- `docker-compose.yml` local: mosquitto + backend + servidor_loja com DetectorGT e a cena
  sintética. Permite testar tudo sem Colab, GPU ou nuvem.
- Streamlit e a ingestão SQLite viram legado e ficam intactos até o React funcionar.

## 4. Mudanças no núcleo (reuso)

- `pipeline.Processador`: separar detecção de geometria.
  - Novo `processar_deteccoes(ts, det_df)`: o trecho atual depois de `self.detector(...)`
    (`pipeline.py:82`), com projeção, fusão e rastreamento.
  - `preparar()` passa a receber as resoluções e um frame de cada câmera, que chegam na mensagem
    `cena`, em vez de um `Instante`.
- Reutilizar sem mudança:
  - `deteccao.criar_detector` (YOLO no Colab, GT na demo e nos testes);
  - `fontes.arquivos` (`repetir`, `tempo_real`);
  - `PublicadorMQTT` e `CaixaDeSaida`;
  - `geometria.projetar_deteccoes`, `fundir_multicamera`, `gerar_planta_de_fundo`;
  - `rastreamento.RastreadorPlanta`;
  - `analytics.classificar_permanencia`, `calcular_kpis`, `mapa_de_calor`, `ocupacao`, `zonas_em_grade`.
- Adaptar `servicos/ingestao.assinar_mqtt` como base do assinante do backend.
- `mensagens.py`:
  - novas `msg_deteccoes` e `msg_cena_loja`;
  - `msg_status` estendida;
  - novo `msg_comando`.
- Backend com interface `Repositorio` e duas implementações, `Firestore` e `Memoria`. A `Memoria`
  mantém o `pytest` e a demo local sem nuvem (princípio II).

## 5. Contratos

**5.1 Tópicos MQTT** (`varejo/{loja}/…`):

| Tópico | Quem publica | QoS / retido | Conteúdo |
|---|---|---|---|
| `deteccoes` | Colab | 1 / não | `{v, sessao, ts, d:[[cam_id, pe_x, pe_y, conf, pe_cortado]]}`: um instante, todas as câmeras |
| `cena` | Colab | 1 / sim | `{v, sessao, cameras:[{cam_id, w, h, jpg_b64}]}`: no início; JPEG ≤ 640 px |
| `status` | Colab | 0 / não | a cada 5 s; campos listados na seção 2 |
| `conexao` | Colab (+ Last Will) | 1 / sim | `"online"` ou `"offline"` |
| `comando` | backend | 1 / sim | `{ligada, fps_amostragem}` |

- **Duplicatas:** com QoS 1, uma mensagem pode chegar repetida. O backend ignora `deteccoes` com
  `ts` menor ou igual ao último processado na mesma `sessao`.

**5.2 API do backend** (`Authorization: Bearer <ID token>`):
- `GET /api/lojas/{loja}/ao-vivo` retorna `{ts, pessoas:[[id,x,y]], trilhas}`. O site consulta a
  cada 1 s.
- `GET /api/lojas/{loja}/status` retorna
  `{online, ultimo_contato_s, atual:{…status}, historico:[{ts, fps, lat_ms_p95, gpu_pct, ram_pct}]}`.
  O site consulta a cada 5 s.
- `GET /api/lojas/{loja}/analise?minutos=15|60|360|1440` retorna
  `{kpis, por_zona, ocupacao_serie, heatmap:{grade, limites, res_m}}`. O backend lê os minutos do
  Firestore, roda o `analytics.py` e guarda o resultado em cache por 30 s.
- `POST /api/lojas/{loja}/simulacao` recebe `{ligada}`, grava no Firestore e publica o `comando`.
- `POST /api/lojas/{loja}/cameras/{cam_id}/calibracao` (multipart, um arquivo JSON): valida, salva
  e recarrega. Em caso de erro devolve 422 com a mensagem.
- `GET /health`.

**5.3 Firestore:**
- `lojas/{loja}`:
  `{nome, limites, zonas:{nome:[x0,x1,y0,y1]}, parametros:{fusao_dist_m, vel_parado, min_permanencia_s}, cameras:{cam_id:{ativa, calibracao}}, simulacao:{ligada}, status_loja, planta_jpg_b64}`.
- `lojas/{loja}/minutos/{AAAAMMDDhhmm}`: `{inicio_ts, pontos:[ts,id,x,y, ts,id,x,y, …]}`.
  O array é **achatado**, porque o Firestore não aceita array aninhado. Cada documento tem cerca de
  30 KB.
- Regras:
  - `lojas/{loja}`: leitura e escrita para usuários autenticados (zonas e parâmetros);
  - `minutos`: sem acesso do cliente, só pelo Admin SDK.

## 6. Features do frontend (React)

Stack: Vite + React + TypeScript, React Router, Firebase JS SDK, Mantine (UI pronta), Recharts e
TanStack Query (polling e cache).

Componentes principais:
- `AuthProvider` e `RotaProtegida`.
- `Layout`: menu lateral com o **selo online/offline da loja**, seletor de loja e seletor de período.
- **`PlantaCanvas`**: planta de fundo + camadas opcionais (heatmap, zonas, pessoas, trilhas).
  É reaproveitado em todas as telas.
- `CartaoKpi`, `TabelaZonas`, `GraficoOcupacao`, `GraficoMetrica`.

| Tela | MVP (semana 1) | Fase 2 (se sobrar tempo) |
|---|---|---|
| Login | e-mail/senha, sair | recuperar senha |
| Visão geral | KPIs (visitantes, ocupação atual/pico, dwell médio, engajamento), tabela por zona, ocupação no tempo | comparação entre períodos |
| Mapa de calor | heatmap + zonas sobre a planta; período 15 min/1 h/6 h/24 h | trajetórias |
| Ao vivo | **pausar/retomar**, pessoas e trilhas curtas na planta, contagem; aviso "abra o Colab para iniciar" quando offline | — |
| Servidor da loja | online/offline + último contato; estado e último erro; fps, latência, GPU/CPU/RAM (números + gráfico de 15 min); tabela de câmeras (fps, frames); mensagens pendentes; modelo, versão, uptime | alertas por e-mail ou push |
| Câmeras | câmeras vindas do Colab; ativa/inativa; **upload do JSON de calibração** com validação e selo "calibrada" | snapshots com as caixas do YOLO |
| Configurações | parâmetros de análise; zonas (tabela editável x0,x1,y0,y1 com preview na planta) | desenhar zonas arrastando |

Ficam fora do MVP: calibração de homografia pelo site, iniciar o Colab pelo site, multiusuário com
papéis, exportar CSV.

## 7. Roadmap (~1 semana)

| Dia | Entrega | Pronto quando |
|---|---|---|
| 1 | Dividir o `Processador` (detecção × geometria); novas mensagens; `servidor_loja/main.py` (fonte → detector → `PublicadorMQTT`, assina `comando`, `status` + Last Will); backend com assinante MQTT, `Repositorio` Memória, `/ao-vivo` e `/status`; compose local com mosquitto | compose local com DetectorGT: pessoas em `/ao-vivo`, `/status` online; `pytest` verde |
| 2 | Firestore (config, zonas, câmeras, minutos agregados, `status_loja`), `/analise`, auth por ID token, `on_snapshot` da config, `/simulacao` → `comando`, upload de calibração com recarga | `/analise` igual ao Streamlit na cena sintética; pausar interrompe as detecções; JSON inválido → 422 |
| 3 | Nuvem: broker gerenciado (usuários, TLS), Cloud Run (min = max = 1, CPU sempre ligada), Secret Manager; `colab.ipynb` (Drive, cópia para `/content`, Secrets, YOLO na GPU) | Colab publicando; documentos de minuto aparecendo no Firestore; fechar o Colab marca offline na hora |
| 4 | Frontend: scaffold, Firebase Auth, Layout com selo online/offline, `PlantaCanvas`, tela Ao vivo com pausar/retomar | login → pessoas se movendo no navegador |
| 5 | Telas Visão geral, Mapa de calor e Servidor da loja | KPIs e heatmap por período; métricas da GPU visíveis |
| 6 | Tela Câmeras (upload de calibração, ativa), Configurações, `firestore.rules`, CORS, deploy no Firebase Hosting | subir calibração e mudar zona pelo site muda a análise |
| 7 | Folga: ajuste ponta a ponta, README/CLAUDE.md, marcar Streamlit e ingestão SQLite como legado | demo completa pela URL do Hosting com o Colab rodando |

A ordem tira o risco cedo: o pipeline dividido e a nuvem ficam prontos antes da interface.

Se o prazo apertar, corte nesta ordem:
1. gráfico de ocupação;
2. gráficos de histórico do status (ficam só os números);
3. Mapa de calor de 24 h;
4. edição de zonas (fica a grade automática).

Pausar/retomar, upload de calibração e o status online/offline ficam, porque foram pedidos
explicitamente.

## 8. Riscos e cuidados

- **Sessão do Colab:** ela cai por inatividade ou pelo limite de horas, e a GPU gratuita nem sempre
  está disponível. Mantenha a aba aberta durante a demo. A `CaixaDeSaida` só guarda as mensagens
  enquanto a sessão existir.
- **Leitura do Drive:** copie os vídeos para `/content` antes de processar.
- **Limites do broker gratuito:** confira o tamanho máximo de mensagem (a `cena` tem os JPEGs) e o
  tráfego mensal. Mantenha `fps_amostragem` entre 2 e 5 e não deixe a simulação rodando sem
  necessidade.
- **Sincronismo:** como a fonte é de arquivos, o `ts` vem do índice do frame, e todas as câmeras de
  um instante chegam juntas na mesma mensagem. A fusão continua correta.
- **Assinatura no Cloud Run:** sem CPU sempre ligada e sem instância fixa, a conexão MQTT cai. Os
  dois parâmetros são obrigatórios no deploy.
- **Firestore:** cada documento de minuto tem limite de 1 MB, e uma consulta de 24 h faz 1.440
  leituras. O backend guarda o resultado em cache.
- **Custos:** a instância fixa do Cloud Run gera custo contínuo. Desligue (`min-instances=0`) fora
  dos períodos de demo.

## Andamento

| Dias | Feature (Spec Kit) | Situação |
|---|---|---|
| 1–2 | [`001-backend-ingestao-loja`](../specs/001-backend-ingestao-loja/) | ✅ implementada; quickstart local validado |
| 3 | [`002-nuvem-colab`](../specs/002-nuvem-colab/): `colab.ipynb` + `deploy/` | ✅ implementada; falta rodar na nuvem real |
| 4–7 | [`003-frontend-react`](../specs/003-frontend-react/): site VIZORA em `frontend/` | ✅ implementada; validada no navegador contra o backend local |

## Próximos passos (histórico)

Cada dia vira uma feature do Spec Kit. Comece por `/speckit-specify` para os dias 1–2: pipeline
dividido, servidor da loja publicando por MQTT, e backend com assinante, Firestore e API.
