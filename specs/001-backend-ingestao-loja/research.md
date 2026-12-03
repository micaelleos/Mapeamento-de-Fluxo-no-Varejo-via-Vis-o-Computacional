# Research: 001-backend-ingestao-loja

Decisões técnicas da feature. A arquitetura geral vem do `docs/roadmap.md`; aqui ficam os detalhes
que o roadmap deixou abertos.

## R1. Onde fica o código dos dois serviços

- **Decision**: o código fica em subpacotes do núcleo, `src/varejo_cv/loja/` e `src/varejo_cv/backend/`,
  com console scripts `varejo-loja` e `varejo-backend`. As pastas de implantação ficam na raiz:
  - `servidor_loja/`: Dockerfile, `config_exemplo.yaml`, README; o `colab.ipynb` fica para o dia 3;
  - `backend/`: Dockerfile, README.
- **Rationale**: os testes importam tudo de um pacote só, sem mexer em `sys.path`, e os dois serviços
  compartilham `mensagens.py`, `geometria.py` e `analytics.py`. A pasta pedida para cada serviço, com
  Docker, continua existindo.
- **Alternatives considered**: um pacote Python independente por pasta (`servidor_loja/main.py`), como
  estava no roadmap. Foi rejeitado porque duplica a instalação, complica os testes e exige um
  `pyproject.toml` por serviço.

## R2. Divisão do `Processador`

- **Decision**: o `Processador` (`src/varejo_cv/pipeline.py`) passa a ter dois métodos públicos:
  - `preparar_cena(resolucoes: dict[cam, (w, h)], frames: dict[cam, ndarray])`: escala as
    calibrações, define limites e zonas e gera a planta. O `gerar_planta_de_fundo` já aceita
    imagens menores que a resolução da calibração, então dá para usar o JPEG reduzido;
  - `processar_deteccoes(ts, det_df) -> Resultado`: projeção → fusão → rastreamento.

  `preparar(instante)` e `processar(instante)` continuam existindo e passam a delegar para os dois
  métodos novos. Assim `varejo-processador` e os testes atuais não mudam.

  O detector deixa de ser obrigatório no construtor (`detector=None` + `sem_detector=True` no
  backend).
- **Rationale**: é a menor mudança que separa as responsabilidades e mantém o caminho legado.
- **Alternatives considered**: duas classes novas (`LojaDetector`, `BackendGeometria`), rejeitado por
  duplicar validação de câmeras e calibração.

## R3. Transporte e tópicos MQTT

- **Decision**: broker EMQX Serverless (TLS 8883), já testado com usuários `colab` e `backend`.
  Tópicos `varejo/{loja}/{deteccoes|cena|status|conexao|comando}`, detalhados em
  `contracts/mqtt.md`. A loja publica pelo `PublicadorMQTT` existente (QoS 1 + `CaixaDeSaida`), com
  duas extensões:
  - `ultima_vontade=(topico, payload)`, registrado com `will_set` antes do `connect`;
  - `assinar(topico, callback)`, para receber o `comando`.
- O backend assina `varejo/+/#` com `clean_session=False` e `client_id` fixo (`varejo-backend`). Assim,
  durante uma queda curta do backend, o broker guarda as mensagens QoS 1.
- O assinante atual (`servicos/ingestao.assinar_mqtt`) ganha os parâmetros `tls` e callback e vira
  base comum.
- **Rationale**: reaproveita o envio com buffer local que já existe e testado.
- **Alternatives considered**: HTTP POST da loja para o backend, rejeitado após a decisão de usar o
  Colab como publicador sem endpoint fixo; broker dentro do Colab, rejeitado por falta de conexões
  de entrada (veja o roadmap).

## R4. Pausar e retomar: semântica

- **Decision**: "pausar" para a fonte (encerra as threads de leitura) e o servidor fica em espera,
  ainda publicando `status` com `estado=pausada`. "Retomar" abre uma **nova sessão**:
  - nova fonte com `ts0 = time.time()`;
  - novo id de sessão;
  - nova mensagem `cena`.
- **Rationale**: com `tempo_real`, segurar a fonte faria o `ts` dos frames ficar atrás do relógio
  real, o que quebraria as janelas de análise por horário. Uma sessão nova reinicia o rastreamento,
  o que é aceitável, e mantém `ts` próximo do relógio real.
- **Alternatives considered**: pausar sem consumir a fila, rejeitado pelo deslocamento de `ts`
  descrito acima.

## R5. Deduplicação de instantes

- **Decision**: o backend guarda `(sessao, ultimo_ts)` por loja e descarta `deteccoes` com sessão
  antiga ou `ts <= ultimo_ts`. Uma sessão diferente com id maior zera o rastreador e exige uma
  `cena` da mesma sessão. Detecções que chegam antes da `cena` ficam numa fila curta (≤ 50
  instantes) e são processadas assim que a cena chega.
- **Rationale**: QoS 1 permite reentrega, e a fonte de arquivos garante `ts` crescente
  (`ts0 + idx_global/fps`, contínuo entre voltas com `repetir`).

## R6. Persistência no Firestore e modelo do histórico

- **Decision**: um documento por **minuto e sessão**,
  `lojas/{loja}/minutos/{AAAAMMDDhhmm}_{sessao}`, com:
  - `inicio_ts` (para consultar por intervalo);
  - `pontos` achatado `[ts, id, x, y, …]`;
  - `instantes` achatado `[ts, n_pessoas, n_det, …]`.

  O buffer do minuto é gravado na virada do minuto e no encerramento.
- **Rationale**:
  - o Firestore não aceita arrays aninhados;
  - a chave com a sessão evita colisão de `track_id` entre sessões (na análise,
    `track_id = sessao * 100000 + id`);
  - `instantes` garante que a ocupação seja calculada como no Streamlit (`instantes.n_pessoas`),
    contando instantes vazios;
  - cerca de 1.440 gravações por dia por loja (SC-009).
- **Alternatives considered**: um documento por instante, rejeitado por estourar a cota; arquivos
  JSONL no Cloud Storage, rejeitado porque seria mais um serviço para configurar.
- **Perda aceita**: se o backend cair sem encerrar limpo, perde-se o minuto em andamento (≤ 60 s).

## R7. Interface `Repositorio`

- **Decision**: um protocolo com as operações:
  - `config(loja)` / `salvar_config(loja, parcial)`;
  - `observar_config(loja, callback)`;
  - `salvar_minuto(loja, doc)` / `minutos(loja, t0, t1)`;
  - `salvar_status(loja, status)`.

  Há duas implementações: `RepositorioMemoria` (testes e compose local) e `RepositorioFirestore`
  (`firebase-admin`, com `on_snapshot` para observar a config). A escolha é por configuração:
  `armazenamento.tipo: memoria|firestore`.
- **Rationale**: atende o princípio II da constituição (testes e demo sem nuvem).

## R8. API e autenticação

- **Decision**: FastAPI + uvicorn no mesmo processo do assinante MQTT, que roda em thread de fundo
  iniciada no `lifespan`. O estado em memória (rastreador, ao vivo, status) fica num objeto `Estado`
  protegido por lock.
- Autenticação por `Authorization: Bearer <ID token>`, validado com
  `firebase_admin.auth.verify_id_token` e injetado como dependência do FastAPI.
- `auth.modo: firebase|desligado`, com padrão `firebase`. O modo `desligado` só é aceito com
  `armazenamento.tipo=memoria`, e o backend recusa iniciar com firebase + auth desligada. Nos testes,
  o modo é `desligado` ou a dependência é sobrescrita.
- CORS configurável (`api.cors_origens`).
- **Rationale**: o caminho mais simples para validar usuários do Firebase Auth sem escrever sessão
  própria.
- **Alternatives considered**: API Gateway na frente do Cloud Run, rejeitado por ser complexidade de
  produção.

## R9. Upload de calibração

- **Decision**: `POST /api/lojas/{loja}/cameras/{cam_id}/calibracao` (multipart, um arquivo JSON).
  - Se o JSON tiver `sensors`, é o formato `nvidia`: usa `carregar_calibracao_nvidia` e extrai `cam_id`.
  - Se tiver `H_img2piso`, é o formato `homografias`: usa a lógica de `carregar_homografias`.

  Os dois carregadores passam a aceitar `dict` além de caminho, por meio de funções internas
  `_calib_de_dict_*`.
- Validações:
  - H 3×3 inversível;
  - a câmera bate com o `cam_id` da URL;
  - largura e altura > 0;
  - o centro da imagem precisa projetar com `w > 0`.
- A calibração é salva como `{formato:"homografia", H_img2piso, largura, altura}`. O formato nvidia
  é convertido para H na entrada, para guardar uma forma só.
- Ao salvar, o backend recarrega as calibrações e refaz `preparar_cena` com os frames da última
  `cena`, que ficam em memória.
- **Observação**: H derivada do formato nvidia perde K e [R|t]. A única consequência é na escolha da
  câmera mais próxima no mosaico da planta, que passa a usar o critério |λ| já previsto em
  `gerar_planta_de_fundo`.

## R10. Status e detecção de offline

- **Decision**: a loja publica `status` a cada 5 s. O backend considera a loja offline se:
  - `conexao == "offline"` (Last Will ou desconexão limpa); ou
  - `agora - ultimo_status_ts > 15 s`.

  O backend guarda 180 amostras (15 min) num `deque` e grava um resumo em `lojas/{loja}.status_loja`
  a cada 60 s.
- Recursos medidos na loja:
  - `psutil` para CPU e RAM;
  - GPU por `pynvml` (pacote `nvidia-ml-py`), que é opcional; sem ele, os campos ficam nulos.
- **Rationale**: o Last Will cobre queda brusca do Colab, e o timeout cobre processo travado com a
  conexão ainda aberta.

## R11. Análise por período

- **Decision**: `GET /api/lojas/{loja}/analise?minutos=15|60|360|1440[&ate=epoch]`. A função
  `backend/analise.py::analisar(minutos_docs, config)` reconstrói os DataFrames e chama, nesta ordem:
  1. `filtrar_trilhas_curtas`;
  2. `classificar_permanencia`;
  3. `calcular_kpis`;
  4. `mapa_de_calor`.

  A série de ocupação é calculada a partir de `instantes`, com reamostragem de 10 s (< 30 min) ou
  1 min, como no Streamlit. O resultado fica em cache por `(loja, minutos, config_versao)` durante
  30 s.
- **Rationale**: a mesma sequência e os mesmos parâmetros do `dashboard/app.py` garantem SC-005.
- Teste de paridade: comparar com a mesma sequência aplicada ao `Banco` SQLite sobre os mesmos dados.

## R12. Dependências novas

- **Decision**: extras novos no `pyproject.toml`:
  - `loja = ["ultralytics>=8.3", "psutil>=5.9", "nvidia-ml-py>=12"]`;
  - `backend = ["fastapi>=0.115", "uvicorn[standard]>=0.30", "firebase-admin>=6.5", "python-multipart>=0.0.9"]`;
  - `dev` ganha `httpx` (TestClient) e `psutil`.

  A loja com `detector.tipo=gt` não exige `ultralytics`, que já é importado só quando necessário.

## R13. Execução local

- **Decision**: o `docker-compose.yml` ganha os serviços `backend` (porta 8080, armazenamento em
  memória, auth desligada) e `loja` (DetectorGT, cena sintética), reaproveitando `mqtt` (mosquitto) e
  `preparar-demo`.
- Os serviços legados (`processador`, `ingestao`, `dashboard`) vão para o perfil `legado`, para não
  publicarem nos mesmos tópicos ao mesmo tempo.
- Para testes sem Docker, usa-se o broker `amqtt` em processo, que já está no extra `dev`.
