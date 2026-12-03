# Feature Specification: Site React (VIZORA) no lugar do Streamlit

**Feature Branch**: `003-frontend-react`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Dias 4–7 do `docs/roadmap.md`: frontend React no Firebase Hosting, com
autenticação, que substitui o Streamlit. Deve permitir configurar, pausar e retomar a simulação,
subir a calibração de cada câmera e monitorar o servidor da loja. Seguir o guia de páginas do design
VIZORA (`docs/design-frontend/`)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Entrar e ver a loja ao vivo (Priority: P1)

A gerente entra com e-mail e senha e vê a planta da loja com as pessoas se movendo, a contagem
atual e um selo online/offline. Ela pode pausar e retomar o servidor da loja.

**Independent Test**: com o backend local e a loja simulada, abrir o site, entrar e ver os pontos
se movendo. Pausar, ver o estado "pausada" e retomar.

**Acceptance Scenarios**:

1. **Given** um usuário cadastrado, **When** ele entra, **Then** vê a tela Visão geral; sem login, as
   telas do produto redirecionam para a tela de entrada.
2. **Given** a loja processando, **When** a gerente abre "Ao vivo", **Then** os pontos se atualizam
   a cada ~1 s com rastros curtos.
3. **Given** a loja processando, **When** ela clica em "Pausar", **Then** em até 10 s o estado
   mostrado é "pausada"; "Retomar" volta a processar.

### User Story 2 - Indicadores por período (Priority: P1)

A gerente escolhe um período (15 min, 1 h, 6 h, 24 h) e vê:
- os KPIs: visitantes, ocupação média e pico, engajamento, permanência e tempo na loja;
- o mapa de calor sobre a planta;
- a ocupação no tempo;
- a tabela por zona.

**Independent Test**: depois de alguns minutos de simulação, os números batem com
`GET /analise` e o mapa de calor aparece sobre a planta.

**Acceptance Scenarios**:

1. **Given** dados no período, **When** a gerente troca o período, **Then** tudo se atualiza.
2. **Given** nenhum dado, **When** a tela abre, **Then** aparecem zeros e um aviso, sem erro.

### User Story 3 - Zonas (Priority: P2)

A gerente vê as zonas sobre a planta, com a conversão de parada de cada uma, e a tabela
completa. Ela edita as zonas (nome e retângulo em metros) e pode voltar ao padrão.

**Acceptance Scenarios**:

1. **Given** uma zona nova salva, **When** a análise recarrega, **Then** ela aparece na tabela.
2. **Given** uma zona inválida (x0 ≥ x1), **When** ela salva, **Then** vê a mensagem de erro do
   servidor.

### User Story 4 - Saúde do sistema (Priority: P1)

Monitorar o servidor da loja:
- online ou offline, há quanto tempo, e o estado;
- versão, modelo e dispositivo;
- fps, latência e fila;
- CPU, RAM e GPU ao longo do tempo;
- a tabela de câmeras.

**Acceptance Scenarios**:

1. **Given** o Colab encerrado, **When** a tela está aberta, **Then** em até 15 s ela mostra
   "offline".
2. **Given** um erro na loja, **When** o status chega, **Then** a mensagem de erro aparece em
   destaque.

### User Story 5 - Câmeras e configurações (Priority: P1)

Por câmera, a gerente vê a imagem, se está calibrada e se está ativa. Ela envia o JSON de
calibração e liga ou desliga a câmera. Em Configurações, ajusta os parâmetros de análise dentro
das faixas permitidas.

**Acceptance Scenarios**:

1. **Given** um JSON válido, **When** ela o envia, **Then** a câmera aparece como "calibrada".
2. **Given** um JSON inválido, **When** ela o envia, **Then** vê o motivo (resposta 422).
3. **Given** um parâmetro fora da faixa, **When** ela salva, **Then** o campo indica o erro.

### User Story 6 - Página inicial do site (Priority: P3)

Uma página pública com a identidade VIZORA: hero, como funciona e o botão "Entrar".

### Edge Cases

- Backend fora do ar: aviso no topo e novas tentativas automáticas.
- Token expirado: o SDK renova; se falhar, volta para a tela de entrada.
- A loja ainda não enviou a cena: a planta mostra um aviso "aguardando a loja".

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Autenticação por e-mail e senha (Firebase Auth); rotas do produto protegidas.
- **FR-002**: Modo local sem Firebase (variáveis não definidas): sem login, para o backend local
  com `auth.modo: desligado`.
- **FR-003**: Todas as leituras e escritas passam pela API do backend com o ID token. O cliente não
  acessa o Firestore (regras negam tudo).
- **FR-004**: Telas:
  - Visão geral, Ao vivo, Zonas e Saúde do sistema;
  - Câmeras e Configurações;
  - Entrar e a página inicial.
- **FR-005**: Visual conforme o design VIZORA:
  - cores `#0B1220`, `#00D1FF`, `#7A5CFF` e fundo `#F4F5F7`;
  - fontes Montserrat e Roboto;
  - menu lateral escuro;
  - cartões brancos;
  - painel escuro da planta;
  - alvos de toque ≥ 44 px.
- **FR-006**: Ao vivo atualiza a cada 1 s; status a cada 5 s; análise a cada 30 s.
- **FR-007**: Implantação no Firebase Hosting (`firebase.json`, SPA rewrite) e `firestore.rules`
  negando acesso do cliente.

## Success Criteria *(mandatory)*

- **SC-001**: Do login aos pontos se movendo: ≤ 10 s.
- **SC-002**: Pausar ou retomar se reflete no estado em ≤ 10 s.
- **SC-003**: Upload de calibração com resposta visível em ≤ 3 s.
- **SC-004**: `npm run build` sem erros de tipo; o site funciona em 1280 px e em 390 px de largura.

## Assumptions

- Lojas: o site usa a lista de `GET /api/lojas`; a loja padrão é a primeira.
- As páginas de marketing além da home (Recursos, Privacidade, Contato) ficam fora do MVP.
- O seletor de período do design ("Hoje / 7 dias / 30 dias") vira 15 min, 1 h, 6 h e 24 h, os
  períodos que a API oferece.
