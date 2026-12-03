# Feature Specification: Servidor da loja publicando detecções e backend que processa e serve os dados

**Feature Branch**: `001-backend-ingestao-loja`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Dias 1–2 do `docs/roadmap.md`: dividir o pipeline (o servidor da loja só
detecta pessoas e publica; o backend faz projeção na planta, fusão, rastreamento e análises), servidor
da loja publicando por mensageria, backend assinando, persistindo e expondo uma API para o futuro
frontend (ao vivo, status da loja, análises por período, pausar/retomar, upload de calibração)."

## User Scenarios & Testing *(mandatory)*

Atores:
- **Operador da demo:** quem liga o servidor da loja (notebook) e acompanha o sistema.
- **Analista da loja:** quem consulta fluxo, permanência e KPIs. Nesta fase, ele consome os dados
  pela API; as telas vêm na próxima feature.
- **Servidor da loja:** o processo que lê os vídeos das câmeras e detecta pessoas.
- **Backend:** o serviço central que recebe as detecções e produz os dados de negócio.

### User Story 1 - Pessoas na planta, ao vivo, a partir das detecções da loja (Priority: P1)

O operador inicia o servidor da loja. Ele lê os vídeos das câmeras, detecta pessoas e publica essas
detecções. O backend recebe as detecções e as converte em pessoas na planta da loja, cada uma com um
identificador que se mantém quando ela passa de uma câmera para outra. O estado atual (quem está
onde, com rastro curto) fica disponível para consulta autenticada.

**Why this priority**: é a nova divisão de responsabilidades e a base de todo o resto. Sem ela não há
dados para status, análises nem frontend.

**Independent Test**: rodar localmente o servidor da loja com o detector simulado na cena sintética e
o backend. Consultar o estado ao vivo e ver as pessoas com posições na planta mudando ao longo do
tempo.

**Acceptance Scenarios**:

1. **Given** o backend em execução e o servidor da loja iniciado com a cena sintética, **When** as
   detecções começam a chegar, **Then** em até 5 segundos a consulta "ao vivo" retorna as pessoas
   com posição em metros na planta.
2. **Given** uma pessoa vista por duas câmeras ao mesmo tempo, **When** o backend processa o
   instante, **Then** ela aparece uma única vez no estado ao vivo.
3. **Given** uma pessoa que sai do campo de uma câmera e entra no de outra, **When** o backend a
   rastreia, **Then** ela mantém o mesmo identificador.
4. **Given** a mesma mensagem de detecções entregue duas vezes, **When** o backend a recebe, **Then**
   o instante é processado uma única vez.

---

### User Story 2 - Monitorar a saúde do servidor da loja (Priority: P1)

O operador quer saber se o servidor da loja está online, em que estado está (pausado, preparando,
processando ou erro) e como está o desempenho: quadros por segundo, latência da detecção, uso de
GPU, CPU e memória, situação de cada câmera, mensagens pendentes de envio e último erro.

**Why this priority**: o servidor da loja roda num notebook que pode cair a qualquer momento. Sem
monitoramento, uma queda passa despercebida e a demo fica sem dados. O usuário pediu isso
explicitamente.

**Independent Test**: com o servidor da loja rodando, consultar o status e ver as métricas
atualizadas. Encerrar o processo da loja abruptamente e ver o status mudar para offline.

**Acceptance Scenarios**:

1. **Given** o servidor da loja em execução, **When** o operador consulta o status, **Then** recebe
   online, o estado atual, as métricas de desempenho e o histórico dos últimos 15 minutos.
2. **Given** o servidor da loja encerrado sem aviso, **When** se passam até 15 segundos, **Then** o
   status passa a offline, com o tempo desde o último contato.
3. **Given** o servidor da loja pausado, **When** o operador consulta o status, **Then** ele aparece
   online e no estado "pausado".
4. **Given** um reinício do backend, **When** o operador consulta o status antes de um novo contato
   da loja, **Then** o último estado conhecido continua disponível.

---

### User Story 3 - Análises por período com histórico persistente (Priority: P2)

O analista pede os indicadores de um período recente (15 min, 1 h, 6 h ou 24 h):
- visitantes únicos, ocupação média e pico, permanência média e taxa de engajamento;
- tabela por zona;
- série de ocupação no tempo;
- mapa de calor sobre a planta.

O histórico sobrevive a reinícios do backend.

**Why this priority**: é o valor de negócio do produto (substitui o painel atual). Depende de a P1
estar funcionando.

**Independent Test**: deixar o sistema rodando a cena sintética por alguns minutos, reiniciar o
backend e consultar a análise dos últimos 15 minutos. Os números devem ser consistentes com os que o
painel atual calcula para os mesmos dados.

**Acceptance Scenarios**:

1. **Given** dados gravados nos últimos 15 minutos, **When** o analista pede a análise de 15 minutos,
   **Then** recebe KPIs, tabela por zona, série de ocupação e mapa de calor.
2. **Given** o backend reiniciado, **When** o analista pede a análise do período anterior ao
   reinício, **Then** os dados continuam disponíveis.
3. **Given** um período sem nenhum dado, **When** o analista pede a análise, **Then** recebe
   indicadores zerados, sem erro.
4. **Given** zonas ou parâmetros de análise alterados na configuração da loja, **When** o analista
   pede uma nova análise, **Then** o resultado reflete a configuração nova.

---

### User Story 4 - Pausar e retomar a simulação remotamente (Priority: P2)

Com o servidor da loja em execução, o operador pausa ou retoma o processamento sem acessar o
notebook. Ao iniciar, o servidor da loja respeita o último comando dado.

**Why this priority**: foi pedido explicitamente e economiza a cota de mensagens e a GPU entre as
demonstrações.

**Independent Test**: com a loja processando, enviar "pausar" e verificar que as detecções param e o
status mostra "pausado". Enviar "retomar" e ver as detecções voltarem.

**Acceptance Scenarios**:

1. **Given** a loja processando, **When** o operador envia "pausar", **Then** em até 10 segundos as
   detecções param e o status mostra "pausado".
2. **Given** a loja pausada, **When** o operador envia "retomar", **Then** em até 10 segundos as
   detecções voltam a chegar.
3. **Given** o último comando foi "pausar", **When** o servidor da loja é iniciado, **Then** ele fica
   pausado até receber "retomar".

---

### User Story 5 - Enviar a calibração de cada câmera (Priority: P3)

O operador envia o arquivo de calibração de uma câmera: homografia por pontos ou o arquivo de
calibração do dataset. O sistema valida o arquivo e passa a usá-lo na projeção sem reiniciar nada.
Também é possível marcar uma câmera como inativa, para que ela seja ignorada.

**Why this priority**: foi pedido explicitamente. Na demo, a calibração inicial pode vir da
configuração padrão, então a funcionalidade pode chegar depois do fluxo principal.

**Independent Test**: enviar uma calibração válida para uma câmera e ver a projeção e a planta
atualizadas. Enviar um arquivo inválido e receber uma mensagem de erro clara, sem afetar a
calibração em uso.

**Acceptance Scenarios**:

1. **Given** uma câmera conhecida, **When** o operador envia uma calibração válida, **Then** ela é
   salva, marcada como "calibrada" e usada nas próximas projeções.
2. **Given** um arquivo malformado ou de outra câmera, **When** o operador o envia, **Then** recebe
   uma rejeição com o motivo, e a calibração anterior continua em uso.
3. **Given** uma câmera marcada como inativa, **When** chegam detecções dela, **Then** elas são
   ignoradas no estado ao vivo e nas análises.

---

### Edge Cases

- **Backend indisponível:** as detecções publicadas pela loja ficam retidas e são entregues quando ele
  volta. Instantes que chegarem fora de ordem ou repetidos são descartados.
- **Mensageria indisponível do lado da loja:** a loja guarda as mensagens localmente enquanto o
  processo existir e reenvia em ordem.
- **Câmera sem calibração:** as detecções dela são ignoradas, e o status mostra a câmera como "sem
  calibração".
- **Nova sessão da loja (reinício do notebook):** o rastreamento recomeça sem misturar
  identificadores das sessões, e a planta é recalculada.
- **Consulta sem autenticação ou com credencial inválida:** é recusada.
- **Período de 24 h com muitos dados:** a análise responde em tempo aceitável; consultas repetidas
  reaproveitam o resultado recente.
- **Detecções acima do horizonte ou com pés cortados:** são descartadas antes da projeção.

## Requirements *(mandatory)*

### Functional Requirements

**Servidor da loja**
- **FR-001**: O servidor da loja MUST ler os vídeos das câmeras configuradas, detectar pessoas e
  publicar, por instante, as detecções de todas as câmeras juntas, com os pontos dos pés em
  coordenadas de imagem.
- **FR-002**: O servidor da loja MUST publicar, ao iniciar uma sessão, a resolução e uma imagem de
  cada câmera, para a montagem da planta.
- **FR-003**: O servidor da loja MUST publicar o próprio status a cada 5 segundos, inclusive quando
  pausado. O status inclui:
  - estado e último erro;
  - tempo ligado, versão e modelo de detecção;
  - quadros por segundo e latência média e p95;
  - métricas por câmera;
  - mensagens pendentes;
  - uso de GPU, CPU e memória.
- **FR-004**: A queda do servidor da loja MUST ser sinalizada ao backend, inclusive quando a queda
  não for limpa.
- **FR-005**: O servidor da loja MUST obedecer aos comandos pausar e retomar, e MUST aplicar o último
  comando vigente ao iniciar.
- **FR-006**: O servidor da loja MUST funcionar com o detector simulado (sem GPU) e com o detector
  real.

**Backend: processamento**
- **FR-007**: O backend MUST converter as detecções em posições na planta (metros), unir detecções da
  mesma pessoa vistas por câmeras diferentes no mesmo instante (nunca duas da mesma câmera) e
  rastrear as pessoas mantendo o identificador entre câmeras.
- **FR-008**: O backend MUST processar cada instante no máximo uma vez por sessão, descartando
  repetições e instantes anteriores ao último processado.
- **FR-009**: O backend MUST montar a planta e os limites da loja a partir da imagem de início de
  sessão e das calibrações.
- **FR-010**: O backend MUST ignorar detecções de câmeras inativas ou sem calibração.

**Backend: persistência**
- **FR-011**: O backend MUST persistir as posições rastreadas, agrupadas por minuto, de modo que o
  histórico sobreviva a reinícios.
- **FR-012**: O backend MUST persistir a configuração da loja: zonas, parâmetros de análise, câmeras
  (ativa e calibração), o estado desejado da simulação, a planta e o último status da loja (atualizado
  pelo menos a cada 60 s).
- **FR-013**: O backend MUST aplicar mudanças de configuração feitas diretamente no armazenamento,
  sem reinício.

**Backend: consulta**
- **FR-014**: O backend MUST oferecer uma consulta do estado ao vivo: pessoas atuais com posição e
  rastro curto.
- **FR-015**: O backend MUST oferecer uma consulta do status da loja: online ou offline, tempo desde o
  último contato, status atual e histórico de 15 minutos. A loja MUST ser considerada offline após
  15 s sem status ou após o sinal de queda.
- **FR-016**: O backend MUST oferecer uma análise para os períodos de 15 min, 1 h, 6 h e 24 h, com:
  - KPIs gerais e por zona;
  - série de ocupação;
  - mapa de calor.

  Os resultados MUST ser equivalentes aos do painel atual para os mesmos dados.
- **FR-017**: O backend MUST oferecer um comando para pausar ou retomar a simulação. O comando fica
  persistido e é entregue à loja mesmo que ela se conecte depois.
- **FR-018**: O backend MUST aceitar o envio da calibração de uma câmera, validar o arquivo
  (formatos: homografia por pontos e calibração do dataset), persistir, aplicar sem reinício e
  rejeitar arquivos inválidos com o motivo.
- **FR-019**: Todas as consultas e comandos do backend, exceto a verificação de saúde, MUST exigir um
  usuário autenticado.

**Operação e qualidade**
- **FR-020**: O sistema completo (loja simulada + backend + mensageria local + armazenamento em
  memória) MUST rodar localmente sem GPU, sem dataset e sem serviços de nuvem, e os testes
  automatizados MUST passar nessas condições.
- **FR-021**: As credenciais (mensageria, nuvem) MUST vir de variáveis de ambiente ou do cofre de
  segredos, nunca de arquivos versionados.

### Key Entities

- **Loja:** a unidade monitorada. Tem nome, limites da planta, imagem da planta, zonas, parâmetros
  de análise, estado desejado da simulação e último status do servidor.
- **Câmera:** pertence a uma loja. Tem identificador, resolução, ativa ou inativa, e calibração
  (transformação imagem → piso).
- **Sessão:** uma execução contínua do servidor da loja. Isola o rastreamento e a deduplicação.
- **Detecção:** um ponto dos pés numa câmera, num instante, com confiança e indicação de pés cortados.
- **Pessoa rastreada:** identificador, posição na planta, número de câmeras que a viram, instante.
- **Minuto de dados:** as posições rastreadas de um minuto de uma loja. É a unidade do histórico.
- **Status da loja:** uma amostra de saúde do servidor (estado, desempenho, câmeras, recursos).
- **Comando:** o estado desejado da simulação (ligada ou pausada) e a taxa de amostragem.
- **Zona:** uma região retangular nomeada da planta, usada nos KPIs por zona.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Até 5 s depois de uma pessoa aparecer nos vídeos, ela é exibida na consulta ao vivo.
- **SC-002**: Na cena sintética, a contagem de pessoas simultâneas no estado ao vivo difere do
  gabarito em no máximo 10% dos instantes (sem dupla contagem entre câmeras).
- **SC-003**: Uma queda do servidor da loja aparece como offline em até 15 s em 100% das tentativas.
- **SC-004**: Pausar ou retomar tem efeito em até 10 s.
- **SC-005**: Na cena sintética, os KPIs da análise de um período diferem em no máximo 1% dos
  calculados pelo painel atual sobre os mesmos dados.
- **SC-006**: Nenhum dado de análise se perde num reinício do backend. Só o rastreamento em curso
  recomeça.
- **SC-007**: A análise de 24 h responde em até 10 s na primeira consulta e em até 1 s nas repetições
  feitas no intervalo de 30 s.
- **SC-008**: Uma pessoa desenvolvedora sobe o sistema completo localmente e roda os testes, sem GPU
  nem nuvem, em até 10 minutos seguindo o README.
- **SC-009**: O volume gravado no armazenamento fica em até ~1.500 gravações de histórico por dia por
  loja em operação contínua, dentro da cota gratuita.

## Assumptions

- **Arquitetura decidida no `docs/roadmap.md`:**
  - o servidor da loja roda no Google Colab (GPU), com vídeos do Google Drive;
  - a mensageria é um broker MQTT gerenciado (EMQX Serverless, já criado e testado com usuários
    distintos para loja e backend);
  - o backend roda num serviço de contêiner com uma única instância contínua;
  - o armazenamento é o Firestore;
  - a autenticação de usuários é o Firebase Auth.
- O notebook do Colab, o deploy na nuvem e as telas do frontend ficam fora desta feature (dias 3 a
  6 do roadmap). Esta feature entrega os serviços, os contratos e a execução local.
- O rastreamento recomeçar quando o backend reinicia é aceitável no MVP (constituição: Simplicidade
  de MVP).
- Uma loja por vez é suficiente na demo, mas os dados são separados por loja.
- O mapeamento câmera → vídeo fica na configuração local do servidor da loja. A lista de câmeras
  conhecida pelo backend vem da mensagem de início de sessão.
- A calibração inicial pode vir da configuração padrão (cena sintética ou `scene_071`). O envio pela
  API a substitui.
- Imagens das câmeras podem sair da loja (constituição v2.0.0, princípio IV). O sistema não faz
  identificação de pessoas.
- O painel Streamlit e a ingestão SQLite atuais continuam funcionando até o frontend novo existir.
