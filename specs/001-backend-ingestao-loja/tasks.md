---

description: "Lista de tarefas da feature 001-backend-ingestao-loja"
---

# Tasks: Servidor da loja publicando detecções e backend que processa e serve os dados

**Input**: documentos de design em `specs/001-backend-ingestao-loja/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/mqtt.md, contracts/api.md,
quickstart.md

**Tests**: incluídos. FR-020 exige testes automatizados sem GPU e sem nuvem, e o plan.md lista os
arquivos de teste. Os testes de cada história vêm na própria fase. A ordem recomendada é escrever o
teste junto ou logo depois da implementação; TDD estrito não é exigido (constituição v2.0.0, II).

**Organization**: tarefas agrupadas por história de usuário (US1–US5 da spec.md).

**Convenções**:
- Código e identificadores em português.
- Novos padrões de configuração vão em `PADRAO` (`src/varejo_cv/config.py`).
- Credenciais só via `${VAR}`.
- Referências do tipo `R4` apontam para `research.md`. `contracts/mqtt.md#status` aponta para a seção
  do contrato.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente).
- **[Story]**: história de usuário (US1…US5).

---

## Phase 1: Setup (infraestrutura compartilhada)

**Purpose**: dependências, configuração e esqueleto dos pacotes novos.

- [x] T001 Atualizar `pyproject.toml` (R12):
  - extras `loja = ["ultralytics>=8.3", "psutil>=5.9", "nvidia-ml-py>=12"]` e
    `backend = ["fastapi>=0.115", "uvicorn[standard]>=0.30", "firebase-admin>=6.5", "python-multipart>=0.0.9"]`;
  - `httpx>=0.27` e `psutil>=5.9` em `dev`;
  - scripts `varejo-loja = "varejo_cv.loja.servico:main"` e `varejo-backend = "varejo_cv.backend.main:main"`;
  - `version = "0.2.0"`.
- [x] T002 [P] Criar os pacotes vazios com docstring em português: `src/varejo_cv/loja/__init__.py`
  e `src/varejo_cv/backend/__init__.py`.
- [x] T003 [P] Estender `PADRAO` em `src/varejo_cv/config.py` com:
  - `loja: {status_cada_s: 5, jpg_lado_max: 640, jpg_qualidade: 70, espera_erro_s: 10}`;
  - `backend: {offline_apos_s: 15, status_persistir_cada_s: 60, historico_status: 180, trilha_ao_vivo_s: 10, fila_pre_cena: 50, cache_analise_s: 30, client_id: "varejo-backend"}`;
  - `armazenamento: {tipo: "memoria", credenciais: None, projeto: None}`;
  - `auth: {modo: "firebase"}`;
  - `api: {host: "0.0.0.0", porta: 8080, cors_origens: []}`.

  Manter as chaves existentes intactas.

---

## Phase 2: Foundational (pré-requisitos bloqueantes)

**Purpose**: contratos de mensagem, divisão do pipeline, transporte MQTT, repositório e esqueleto da
API, que todas as histórias usam.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase.

- [x] T004 Dividir o `Processador` em `src/varejo_cv/pipeline.py` (R2):
  - `__init__(cfg, calibs=None, detector=None, sem_detector=False)`. Com `sem_detector`, não chama
    `criar_detector`.
  - `preparar_cena(resolucoes: dict[str, tuple[int,int]], frames: dict[str, np.ndarray] | None)`:
    escala as calibrações para a resolução real e define limites, zonas e planta. Com `frames=None`,
    a planta fica `None`.
  - `processar_deteccoes(ts, det: pd.DataFrame, cameras: list[str]) -> Resultado`: projeção, fusão e
    rastreamento, o trecho atual depois de `self.detector(...)`.
  - `preparar(instante)` e `processar(instante)` passam a delegar para esses dois métodos, sem mudar
    o comportamento.
  - Novo método `redefinir_calibracoes(calibs)`, que troca as calibrações e marca que é preciso
    preparar de novo.
  - Câmeras sem calibração deixam de gerar `KeyError` no construtor quando `sem_detector=True`: são
    só registradas em `self.cameras_sem_calibracao`.
- [x] T005 [P] Criar `tests/test_pipeline_dividido.py`:
  - com `cfg_base`, `processar(instante)` dá o mesmo resultado que
    `processar_deteccoes(instante.ts, detector(instante.pacotes), cams)` numa segunda instância (mesmas
    pessoas e IDs);
  - `preparar_cena` com JPEG reduzido gera uma planta do mesmo tamanho.
- [x] T006 [P] Adicionar as mensagens v2 em `src/varejo_cv/mensagens.py` (contracts/mqtt.md), mantendo
  as v1:
  - `VERSAO_LOJA = 2`, `topico(...)` reaproveitado;
  - `msg_deteccoes(sessao, ts, cams, det_df, lat_ms)`, com `d = [cam_id, pe_x, pe_y, conf, int(pe_cortado)]`
    arredondados a 0,1 px;
  - `ler_deteccoes(payload) -> (sessao, ts, cams, DataFrame com COLUNAS_DET mínimas)`;
  - `msg_cena_loja(sessao, ts, cameras: list[dict], frames: dict, lado_max, qualidade)`, que reduz o
    JPEG;
  - `ler_cena_loja(payload) -> (sessao, resolucoes, frames_bgr, canais)`;
  - `msg_status_loja(**campos)` com todos os campos de contracts/mqtt.md#status;
  - `msg_comando(ligada, ts)` e `ler_comando`.
- [x] T007 [P] Criar `tests/test_mensagens_v2.py`: ida e volta de `deteccoes`, `cena` e `comando`;
  `cena` com 4 câmeras de 1920×1080 ≤ 250 KB; payload com `v` desconhecido é rejeitado por
  `ler_*` (ValueError).
- [x] T008 [P] Estender `PublicadorMQTT` em `src/varejo_cv/publicador.py` (R3):
  - parâmetro `ultima_vontade: tuple[str, str] | None`, aplicado com `will_set(topico, payload, qos=1, retain=True)`
    antes do `connect_async`;
  - `assinar(topico, callback)`, registrado e reassinado em cada `on_connect`;
  - `publicar_direto(topico, texto, retain, qos)`, sem passar pela `CaixaDeSaida`, para `status`
    (QoS 0) e `conexao`;
  - `online_ao_conectar: tuple[str,str] | None`, publicado em cada `on_connect`.

  Manter a API atual compatível.
- [x] T009 [P] Generalizar `assinar_mqtt` em `src/varejo_cv/servicos/ingestao.py`:
  - nova função `criar_assinante(host, porta, usuario, senha, tls, client_id, topicos, ao_receber, ao_conectar=None) -> mqtt.Client`,
    com `tls_set(cert_reqs=CERT_REQUIRED)` quando `tls` e `clean_session=False`;
  - `assinar_mqtt` passa a usá-la, ganhando o parâmetro `tls`, e o `main` ganha `--tls`.
- [x] T010 [P] Criar `src/varejo_cv/backend/repositorio.py` (R7):
  - `Repositorio` (Protocol) com `config(loja) -> dict`, `salvar_config(loja, parcial: dict)` (merge
    raso por chave de primeiro nível; `cameras` com merge por câmera),
    `observar_config(loja, callback)`, `salvar_minuto(loja, doc)`, `minutos(loja, t0, t1) -> list[dict]`
    e `salvar_status(loja, resumo)`;
  - `RepositorioMemoria` thread-safe, que chama os callbacks de `observar_config` em `salvar_config`;
  - `criar_repositorio(cfg)`, que escolhe por `armazenamento.tipo` (a implementação Firestore entra
    em T034).

  Seguir os campos de `data-model.md` (Loja, Câmera, Minuto de dados).
- [x] T011 Criar `src/varejo_cv/backend/estado.py` (esqueleto usado por todas as histórias):
  - classe `EstadoLoja(loja, cfg, repo)` com lock;
  - atributos da seção "Em memória" de `data-model.md`;
  - função `config_versao(cfg_loja) -> str` (hash curto de `zonas` + `parametros` + `cameras`);
  - `RegistroLojas`, que cria `EstadoLoja` sob demanda por id de loja.
- [x] T012 Criar `src/varejo_cv/backend/api.py` com:
  - `criar_app(registro, assinante, cfg) -> FastAPI`;
  - `GET /health` conforme contracts/api.md;
  - dependência `usuario_autenticado` (R8): `firebase_admin.auth.verify_id_token` com
    `Authorization: Bearer`, **401** se ausente ou inválido, ignorada se `auth.modo == "desligado"`;
  - dependência `estado_da_loja` (**404** para loja desconhecida);
  - CORS por `api.cors_origens`;
  - `lifespan` que inicia e para o assinante.
- [x] T013 Criar `src/varejo_cv/backend/main.py`:
  - `main(argv)` com `--config`, `--log` e `--mqtt-host`;
  - carrega a config, recusa iniciar se `auth.modo == "desligado"` com `armazenamento.tipo != "memoria"`
    (mensagem clara);
  - inicializa o `firebase_admin` se necessário e roda o `uvicorn` em `api.host:api.porta`.
- [x] T014 [P] Criar `configs/backend_local.yaml`:
  - `loja: demo_sintetica`; `armazenamento.tipo: memoria`; `auth.modo: desligado`;
  - `saida.mqtt` em `localhost:1883` sem TLS;
  - `calibracao` nvidia da cena sintética; `planta.limites [0,20,0,12]`;
  - as zonas de `configs/demo_sintetica.yaml`.
- [x] T015 [P] Criar `configs/backend_nuvem.yaml`:
  - `armazenamento.tipo: firestore`; `auth.modo: firebase`;
  - MQTT com `${MQTT_HOST}`, `${MQTT_PORTA:-8883}`, `tls: true`, `${MQTT_USUARIO_BACKEND}` e
    `${MQTT_SENHA_BACKEND}`;
  - `api.cors_origens` via `${CORS_ORIGENS:-}`.

**Checkpoint**: mensagens, pipeline dividido, publicador e assinante prontos; `pytest` verde.

---

## Phase 3: User Story 1 - Pessoas na planta, ao vivo (Priority: P1) 🎯 MVP

**Goal**: a loja publica detecções e cena, e o backend projeta, funde, rastreia e expõe
`GET /api/lojas/{loja}/ao-vivo`.

**Independent Test**: `quickstart.md` passos 2–3. Com amqtt local, `varejo-loja` (DetectorGT) e
`varejo-backend`, o ao vivo mostra pessoas em ≤ 5 s com IDs estáveis.

- [x] T016 [US1] Criar o núcleo do servidor da loja em `src/varejo_cv/loja/servico.py`:
  - classe `ServidorLoja(cfg, publicador)` com `iniciar_sessao()`: `criar_fonte(cfg)` com
    `ts0 = time.time()` e `sessao = int(time.time()*1000)`;
  - no primeiro instante publica `cena` (retida, `msg_cena_loja`);
  - para cada instante: roda `criar_detector(cfg)`, descarta nada (o descarte é no backend) e publica
    `deteccoes` (`msg_deteccoes`);
  - `executar(max_instantes=None)` (laço simples, sem comando por enquanto);
  - `main(argv)` com `--config`, `--mqtt-host`, `--max-instantes` e `--log`.
- [x] T017 [P] [US1] Criar `servidor_loja/config_exemplo.yaml`:
  - base em `configs/demo_sintetica.yaml` (fonte de arquivos, `tempo_real`, `repetir`, DetectorGT);
  - `saida.mqtt` com `${MQTT_HOST:-localhost}`, `${MQTT_PORTA:-1883}`, `tls: ${MQTT_TLS:-false}`,
    `${MQTT_USUARIO}` e `${MQTT_SENHA}`;
  - bloco comentado para `detector.tipo: yolo` (`device: cuda:0`).
- [x] T018 [US1] Implementar o processamento em `src/varejo_cv/backend/estado.py`:
  - `EstadoLoja.receber_cena(payload)`: aplica R5 (sessão nova zera o rastreador; sessão antiga é
    descartada);
  - cria `Processador(cfg_loja, calibs, sem_detector=True)` com as calibrações da config ou do
    repositório, chama `preparar_cena(resolucoes, frames)`, guarda `frames_cena` e processa a
    `fila_pre_cena`;
  - persiste `limites` e `planta_jpg_b64` com `repo.salvar_config`, respeitando `data-model.md`
    Loja.limites e Loja.planta_jpg_b64. Se passar do limite de tamanho, reduzir a qualidade do JPEG;
  - registra em `cameras.{id}.resolucao` (`data-model.md` Câmera.resolucao).
- [x] T019 [US1] Implementar `EstadoLoja.receber_deteccoes(payload)` em
  `src/varejo_cv/backend/estado.py`:
  - deduplicação por `(sessao, ultimo_ts)` (R5); antes da cena, enfileira até `backend.fila_pre_cena`;
  - filtra câmeras sem calibração (FR-010) e chama `processar_deteccoes`;
  - atualiza `ao_vivo` (pessoas + trilhas de `backend.trilha_ao_vivo_s`);
  - acumula `pontos` e `instantes` no `buffer_minuto`, sem persistir ainda (T034).
- [x] T020 [US1] Criar `src/varejo_cv/backend/assinante.py`:
  - classe `AssinanteBackend(cfg, registro)` que usa `criar_assinante` (T009) com
    `client_id = backend.client_id` e tópicos `varejo/+/deteccoes`, `varejo/+/cena`,
    `varejo/+/status` e `varejo/+/conexao`;
  - roteia por tipo para o `EstadoLoja` da loja do tópico;
  - ignora `instante` (legado) e registra payload inválido sem derrubar o laço;
  - `iniciar()`/`parar()` e `conectado`.
- [x] T021 [US1] Adicionar `GET /api/lojas/{loja}/ao-vivo` em `src/varejo_cv/backend/api.py`, no
  formato de contracts/api.md (`pessoas`, `trilhas`, `limites`, `sessao`, `ts`; vazio sem sessão).
- [x] T022 [P] [US1] Criar `tests/test_backend_estado.py` com casos US1. Cada caso injeta mensagens
  geradas com `msg_cena_loja`/`msg_deteccoes` a partir da cena sintética e do `DetectorGT`, sem
  broker:
  - pessoas aparecem no ao vivo;
  - duplicata e `ts` antigo são descartados;
  - detecções antes da cena são processadas depois;
  - sessão nova zera os IDs;
  - pessoa vista por 2 câmeras conta uma vez;
  - a contagem fica perto do gabarito em ≥ 90% dos instantes (SC-002).
- [x] T023 [P] [US1] Criar `tests/test_backend_api.py` (primeira parte), com `TestClient` e
  `auth.modo=desligado`: `/health` 200; ao vivo vazio antes da cena e preenchido depois de injetar
  mensagens; loja inexistente 404; com `auth.modo=firebase` e sem token, 401 (dependência
  sobrescrita para não chamar o Firebase).

**Checkpoint**: MVP do fluxo de dados, com a US1 verificável isoladamente.

---

## Phase 4: User Story 2 - Monitorar a saúde do servidor da loja (Priority: P1)

**Goal**: status a cada 5 s com recursos, Last Will, offline em ≤ 15 s e
`GET /api/lojas/{loja}/status`.

**Independent Test**: `quickstart.md` passo 4. Status `online` e `processando`; com `kill -9` na
loja, `online=false` em ≤ 15 s.

- [x] T024 [P] [US2] Criar `src/varejo_cv/loja/recursos.py`: `medir_recursos() -> dict` com
  `cpu_pct` e `ram_pct` (psutil) e `gpu_nome`, `gpu_pct` e `gpu_mem_pct` (pynvml). Sem GPU ou sem a
  biblioteca, retorna `None` nesses campos, sem exceção. `psutil` é importado de forma tardia.
- [x] T025 [US2] Publicar status em `src/varejo_cv/loja/servico.py`:
  - thread `status` a cada `loja.status_cada_s` com `msg_status_loja`, usando `publicar_direto`,
    QoS 0: estado, erro, uptime, versão, modelo, dispositivo, `fps`/`lat_ms_*`/`cameras` dos últimos
    30 s, pendentes e recursos;
  - publicador criado com `ultima_vontade=(…/conexao, "offline")` e
    `online_ao_conectar=(…/conexao, "online")`;
  - publica `offline` retido ao encerrar normalmente;
  - exceções na fonte ou no detector levam a `estado=erro` com a mensagem, sem derrubar o processo.
- [x] T026 [US2] Implementar em `src/varejo_cv/backend/estado.py`:
  - `receber_status(payload)`: guarda o `ultimo`, acrescenta ao `historico` (`deque` de
    `backend.historico_status`) e atualiza `ultimo_contato_ts`;
  - `receber_conexao(texto)`;
  - `online()` (R10: offline se `conexao=="offline"` ou mais de `backend.offline_apos_s` sem status);
  - persistência do resumo a cada `backend.status_persistir_cada_s` via `repo.salvar_status`, no
    formato de `data-model.md` Resumo de status;
  - na inicialização, carrega `status_loja` do repositório como `atual` provisório.
- [x] T027 [US2] Adicionar `GET /api/lojas/{loja}/status` em `src/varejo_cv/backend/api.py`
  (contracts/api.md: `online`, `ultimo_contato_s`, `atual`, `historico`).
- [x] T028 [P] [US2] Acrescentar a `tests/test_backend_estado.py` os casos de status:
  - online depois do status;
  - offline depois de `conexao=offline`;
  - offline por timeout (relógio injetável em `EstadoLoja`);
  - histórico limitado a 180 amostras;
  - `atual` restaurado do repositório depois de recriar o `EstadoLoja`.
- [x] T029 [P] [US2] Criar `tests/test_loja_servico.py` (status) com um publicador falso em memória:
  - o status é emitido com `estado=processando` e os campos obrigatórios;
  - o Last Will e o `online` são configurados;
  - um erro no detector vira `estado=erro`.

**Checkpoint**: US1 e US2 funcionando, ou seja, o MVP P1 completo.

---

## Phase 5: User Story 3 - Análises por período com histórico persistente (Priority: P2)

**Goal**: minutos persistidos (Firestore), `GET /analise` com paridade com o Streamlit e mudanças de
config aplicadas sem reinício.

**Independent Test**: `quickstart.md` passo 6 e `test_analise_paridade_streamlit`.

- [x] T030 [US3] Implementar a gravação do minuto em `src/varejo_cv/backend/estado.py` (R6):
  - na virada do minuto de `ts`, em sessão nova e em `fechar()`, grava
    `lojas/{loja}/minutos/{AAAAMMDDhhmm}_{sessao}` via `repo.salvar_minuto`;
  - arrays achatados conforme `data-model.md` Minuto.pontos (múltiplo de 4) e Minuto.instantes
    (múltiplo de 3), com Minuto.inicio_ts no início do minuto em UTC;
  - se o documento passar de ~900 KB (limite em `data-model.md`), dividir em
    `…_{sessao}_{parte}`.
- [x] T031 [US3] Criar `src/varejo_cv/backend/analise.py` (R11):
  - `analisar(docs, cfg_loja, de, ate) -> dict`;
  - reconstrói `pontos` (`track_id_global = sessao*100000 + id`) e `instantes`;
  - aplica `filtrar_trilhas_curtas`, `classificar_permanencia`, `calcular_kpis`, `mapa_de_calor` e a
    série de ocupação, com os parâmetros de `data-model.md` Loja.parametros e as zonas de
    Loja.zonas (`"auto"` ou vazio → `zonas_em_grade`);
  - `ocupacao_agora`, `ocupacao_media` e `ocupacao_pico` vêm de `instantes`;
  - período vazio → estrutura zerada;
  - serializa no formato de contracts/api.md (grade arredondada a 3 casas).
- [x] T032 [US3] Adicionar `GET /api/lojas/{loja}/analise` em `src/varejo_cv/backend/api.py`:
  - valida `minutos ∈ {15,60,360,1440}` (422);
  - `ate` opcional;
  - lê `repo.minutos(loja, de, ate)` e acrescenta o `buffer_minuto` ainda não gravado;
  - cache por `(loja, minutos, config_versao)` durante `backend.cache_analise_s`.
- [x] T033 [US3] Aplicar mudanças de config em `src/varejo_cv/backend/estado.py`:
  - `EstadoLoja` registra `repo.observar_config`;
  - ao mudar Loja.zonas ou Loja.parametros, valida contra `data-model.md` Loja.zonas e
    Loja.parametros (descarta valor inválido com aviso e mantém o anterior);
  - recalcula `config_versao`, atualiza `fusao.dist_m` do `Processador` e invalida o cache.
- [x] T034 [P] [US3] Implementar `RepositorioFirestore` em `src/varejo_cv/backend/repositorio.py`:
  - `firebase_admin.firestore`;
  - `config`/`salvar_config` com `set(merge=True)`;
  - `observar_config` com `on_snapshot` do documento da loja;
  - `salvar_minuto` com `document(id).set`;
  - `minutos` com `where("inicio_ts", ">=", t0 - 60).where("inicio_ts", "<=", t1)`;
  - `salvar_status` com `update({"status_loja": …})`.

  Registrar em `criar_repositorio`.
- [x] T035 [P] [US3] Criar `tests/test_backend_analise.py`:
  - `test_analise_paridade_streamlit`: os mesmos pontos gravados no `Banco` SQLite (via
    `PublicadorJSONL` + `importar_jsonl`) e no `RepositorioMemoria` dão KPIs com diferença ≤ 1%
    (SC-005);
  - período vazio retorna KPIs zerados;
  - mudar as zonas pelo repositório muda `por_zona` e `config_versao`;
  - IDs de sessões diferentes não colidem;
  - documento de minuto com arrays de tamanho múltiplo de 4/3.
- [x] T036 [P] [US3] Acrescentar a `tests/test_backend_api.py` os casos de `/analise`: 200 com
  estrutura completa, 422 para `minutos=7` e cache (duas chamadas seguidas devolvem o mesmo objeto
  sem recalcular).

**Checkpoint**: análises e histórico persistente funcionando.

---

## Phase 6: User Story 4 - Pausar e retomar remotamente (Priority: P2)

**Goal**: `POST /simulacao` publica `comando` retido; a loja pausa e retoma com sessão nova (R4).

**Independent Test**: `quickstart.md` passo 5.

- [x] T037 [US4] Implementar o ciclo de comando em `src/varejo_cv/loja/servico.py`:
  - `assinar(varejo/{loja}/comando)`, guardando o último `ligada`; sem comando retido, assume
    `ligada=true`;
  - laço principal: se `ligada` e sem sessão → `iniciar_sessao()` (`estado=preparando` →
    `processando`); se `!ligada` e com sessão → `fonte.parar()`, fecha a sessão e vai para
    `estado=pausada`;
  - em `erro`, depois de `loja.espera_erro_s`, tenta uma nova sessão se `ligada`;
  - a checagem do comando é feita a cada instante e a cada 1 s quando pausada.

  Seguir as transições de `data-model.md`.
- [x] T038 [US4] Adicionar `POST /api/lojas/{loja}/simulacao` em `src/varejo_cv/backend/api.py` e
  `AssinanteBackend.publicar_comando(loja, ligada)` em `src/varejo_cv/backend/assinante.py`:
  - publica `msg_comando` retido com QoS 1;
  - **503** se o MQTT estiver desconectado, sem gravar;
  - grava `data-model.md` Loja.simulacao (`ligada` + `atualizado_ts`) via `repo.salvar_config`.
- [x] T039 [P] [US4] Acrescentar a `tests/test_loja_servico.py`:
  - comando `ligada=false` leva a `pausada` e para as `deteccoes`;
  - `ligada=true` abre uma sessão nova (novo `sessao` e nova `cena`);
  - ao iniciar com o comando retido `ligada=false`, a loja fica pausada.

  Usar o publicador falso com entrega síncrona do comando e `max_instantes`.
- [x] T040 [P] [US4] Acrescentar a `tests/test_backend_api.py` os casos de `/simulacao`: 200 grava
  `simulacao` e chama `publicar_comando`; 503 com o assinante desconectado.

**Checkpoint**: pausar e retomar ponta a ponta.

---

## Phase 7: User Story 5 - Enviar a calibração de cada câmera (Priority: P3)

**Goal**: upload validado, aplicado sem reinício, e câmeras inativas ignoradas.

**Independent Test**: `quickstart.md` passo 7.

- [x] T041 [US5] Refatorar `src/varejo_cv/calibracao.py` (R9):
  - `calib_de_dict_nvidia(dados, cam_id)` e `calib_de_dict_homografia(dados)`, usadas pelos
    carregadores de arquivo existentes;
  - `validar_calibracao(calib, cam_id_esperado)` (H 3×3 inversível, largura e altura > 0, centro da
    imagem com w > 0), que levanta `ValueError` com a mensagem em português;
  - `calib_para_dict(calib)` e `calib_de_armazenada(d)` no formato de `data-model.md`
    Câmera.calibracao (H achatada com 9 números).
- [x] T042 [US5] Implementar `EstadoLoja.aplicar_calibracao(cam_id, calib)` e o carregamento inicial
  em `src/varejo_cv/backend/estado.py`:
  - as calibrações vêm da config (`origem: "config"`) e são sobrescritas pelas armazenadas em
    `data-model.md` Câmera.calibracao;
  - ao aplicar: `Processador.redefinir_calibracoes` e `preparar_cena` de novo com `frames_cena`;
  - persiste limites e planta.

  Também filtrar câmeras com `data-model.md` Câmera.ativa `false` em `receber_deteccoes` e reagir à
  mudança de `ativa` pelo `observar_config`.
- [x] T043 [US5] Adicionar `POST /api/lojas/{loja}/cameras/{cam_id}/calibracao` em
  `src/varejo_cv/backend/api.py`:
  - multipart `arquivo` ≤ 2 MB;
  - detecta o formato (`sensors` → nvidia; `H_img2piso` → homografia);
  - valida, salva em `cameras.{cam_id}.calibracao` (`origem: "upload"`, `enviado_ts`) e aplica;
  - **422** com o motivo (lista em contracts/api.md), sem alterar a calibração em uso.
- [x] T044 [P] [US5] Criar `tests/test_calibracao_upload.py`:
  - os dois formatos aceitos;
  - JSON inválido, H singular, `cam_id` divergente e câmera ausente no arquivo nvidia geram
    `ValueError`;
  - ida e volta `calib_para_dict`/`calib_de_armazenada` preserva a projeção.
- [x] T045 [P] [US5] Acrescentar a `tests/test_backend_api.py` os casos de calibração e câmera
  inativa:
  - upload válido dá 200 e muda `limites`;
  - upload inválido dá 422 e o ao vivo continua;
  - câmera marcada inativa via repositório deixa de contribuir com pessoas.

**Checkpoint**: todas as histórias funcionando isoladamente.

---

## Phase 8: Polish & implantação local

**Purpose**: pastas de implantação com Docker, compose, documentação e validação final.

- [x] T046 [P] Criar `servidor_loja/Dockerfile` (base `python:3.11-slim`, ffmpeg/libgl como em
  `docker/Dockerfile`, `pip install -e ".[loja]"`, `CMD varejo-loja --config servidor_loja/config_exemplo.yaml`)
  e `servidor_loja/README.md`: rodar local, com Docker e com YOLO/EMQX; o Colab fica marcado como
  "dia 3".
- [x] T047 [P] Criar `backend/Dockerfile` (`pip install -e ".[backend]"`, `EXPOSE 8080`,
  `CMD varejo-backend --config ${CONFIG:-configs/backend_local.yaml}`) e `backend/README.md`
  (variáveis, modos de armazenamento e auth, rotas com link para os contratos).
- [x] T048 Atualizar `docker-compose.yml` (R13):
  - novos serviços `backend` (porta 8080, `configs/backend_local.yaml`, depende de `mqtt`) e `loja`
    (`servidor_loja/config_exemplo.yaml`, depende de `preparar-demo` e `mqtt`);
  - `processador`, `ingestao` e `dashboard` no perfil `legado`.
- [x] T049 [P] Atualizar `README.md` e `CLAUDE.md`: nova arquitetura (loja → MQTT → backend), novos
  comandos `varejo-loja`/`varejo-backend`, extras `loja`/`backend` e o legado.
- [x] T050 Rodar `pytest` completo e o roteiro de `specs/001-backend-ingestao-loja/quickstart.md`,
  passos 1–7 (local, sem nuvem). Registrar o resultado e os desvios no fim do quickstart.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (1)** → **Foundational (2)**, que bloqueia todas as histórias.
- **US1 (3)** depende só da fase 2. **US2 (4)** usa `ServidorLoja` e `EstadoLoja` criados na US1
  (T016, T018), mas o teste dela é independente. **US3 (5)** depende do `buffer_minuto` da US1
  (T019). **US4 (6)** depende de `ServidorLoja` (T016) e de `AssinanteBackend` (T020). **US5 (7)**
  depende de `EstadoLoja.receber_cena` (T018).
- **Polish (8)** depois das histórias desejadas.

### Within Each User Story

- Mensagens/modelos → estado/serviço → rota da API → testes da história.
- Tarefas no mesmo arquivo (`estado.py`, `api.py`, `servico.py`) são sequenciais, mesmo em histórias
  diferentes.

### Parallel Opportunities

- Setup: T002 ∥ T003, depois de T001.
- Foundational: T005, T006, T007, T008, T009, T010, T014 e T015 em paralelo depois de T004
  (T005 depende de T004; T007 de T006). T011 → T012 → T013 em sequência.
- US1: T017, T022 e T023 em paralelo com a cadeia T016 → T018 → T019 → T020 → T021.
- US2: T024 ∥ T028 ∥ T029; T025, T026 e T027 em sequência.
- US3: T034 ∥ T035 ∥ T036 com T030 → T031 → T032 → T033.
- Polish: T046 ∥ T047 ∥ T049.

---

## Parallel Example: User Story 1

```bash
# Enquanto alguém implementa T016 → T018 → T019 → T020 → T021:
Task: "T017 Criar servidor_loja/config_exemplo.yaml"
Task: "T022 Criar tests/test_backend_estado.py (casos US1)"
Task: "T023 Criar tests/test_backend_api.py (health, ao-vivo, 401/404)"
```

## Parallel Example: User Story 3

```bash
Task: "T034 RepositorioFirestore em src/varejo_cv/backend/repositorio.py"
Task: "T035 tests/test_backend_analise.py (paridade com o Streamlit)"
Task: "T036 casos /analise em tests/test_backend_api.py"
```

---

## Implementation Strategy

### MVP primeiro (dia 1 do roadmap)

1. Fases 1 e 2 (Setup + Foundational).
2. Fase 3 (US1). **Parar e validar**: quickstart passos 2–3.
3. Fase 4 (US2). Com isso as duas P1 estão prontas, e já é uma demo útil (ao vivo + status).

### Incremental (dia 2 do roadmap)

4. US3 (análise + Firestore). Valida a paridade com o Streamlit.
5. US4 (pausar/retomar).
6. US5 (calibração).
7. Polish (Docker/compose/docs) + quickstart completo.

### Se o prazo apertar

- Cortar nesta ordem: T034 (Firestore) só no dia 3, junto com o deploy, mantendo `RepositorioMemoria`;
  depois US5 (calibração padrão da config).
- Pausar/retomar e o status ficam, porque foram pedidos explicitamente.

---

## Notes

- [P] = arquivos diferentes e sem dependência pendente.
- Rodar o `pytest` ao fim de cada fase; os testes existentes não podem quebrar.
- Fazer commit por fase ou grupo lógico de tarefas.
- Nenhuma credencial em YAML: sempre `${VAR}` (FR-021).
