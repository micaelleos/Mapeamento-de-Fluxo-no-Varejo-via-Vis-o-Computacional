# Feature Specification: Loja no Colab e backend na nuvem

**Feature Branch**: `002-nuvem-colab`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Dia 3 do `docs/roadmap.md`: criar um notebook Jupyter para rodar no
Google Colab que lê os vídeos das câmeras do Google Drive, roda o YOLO na GPU e publica no broker
MQTT (EMQX); preparar a implantação do backend na nuvem (Cloud Run + Firestore + Firebase Auth +
Secret Manager)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Rodar o servidor da loja no Colab (Priority: P1)

O operador abre o notebook no Colab, com runtime de GPU, e informa:
- a pasta do Drive com os vídeos (uma pasta por câmera);
- o nome da loja;
- o modelo de detecção.

As credenciais do broker ficam nos segredos do Colab. Executando as células em ordem, o notebook
confere a GPU, monta o Drive, instala o projeto, copia os vídeos, mostra uma prévia das detecções e
passa a publicar continuamente, até ser interrompido ou pausado pelo site.

**Why this priority**: é a fonte de dados de toda a demo e foi pedido explicitamente.

**Independent Test**: executar o notebook com os vídeos da cena sintética ou da `scene_071` no Drive e
ver mensagens chegando no broker (console do EMQX ou backend local) e o status com a GPU.

**Acceptance Scenarios**:

1. **Given** um runtime com GPU e os vídeos no Drive, **When** o operador executa todas as células,
   **Then** em até 5 minutos as detecções começam a ser publicadas e o status mostra o nome da GPU.
2. **Given** os segredos do broker ausentes, **When** o operador executa a célula de credenciais,
   **Then** ele recebe uma mensagem clara dizendo quais segredos criar, e nada é publicado.
3. **Given** uma pasta sem vídeos no formato esperado, **When** o notebook procura as câmeras,
   **Then** ele lista o que encontrou e explica o formato esperado.
4. **Given** o notebook rodando, **When** o operador interrompe a célula, **Then** a loja publica
   "offline" e encerra.
5. **Given** os vídeos ainda não estão no Drive, **When** o operador ativa a célula opcional de
   download, **Then** as câmeras escolhidas da `scene_071` são baixadas para a pasta do Drive.

### User Story 2 - Backend na nuvem (Priority: P1)

O operador implanta o backend na nuvem com um script e um passo a passo: projeto Firebase, Firestore,
usuários do Auth, segredos do broker e deploy de uma instância contínua. Depois disso, o backend
recebe as mensagens do Colab, grava no Firestore e responde à API com autenticação.

**Why this priority**: sem o backend na nuvem, o site publicado não tem dados.

**Independent Test**: com o Colab publicando, chamar `/health` da URL do serviço (`mqtt_conectado:
true`) e ver documentos de minuto no Firestore.

**Acceptance Scenarios**:

1. **Given** um projeto GCP com faturamento, **When** o operador segue o passo a passo e roda o script,
   **Then** o serviço sobe com uma instância fixa e as credenciais vêm do cofre de segredos.
2. **Given** o serviço no ar, **When** a API é chamada sem token, **Then** a resposta é 401.

### Edge Cases

- Sessão do Colab cai: o broker publica "offline" (Last Will) e o site mostra a loja offline.
- GPU indisponível no plano gratuito: o notebook avisa e roda em CPU com um modelo menor e fps menor.
- Vídeos com durações diferentes: a fonte sincroniza pelo índice do frame e repete em loop.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O notebook MUST conferir a GPU e avisar quando ela não estiver disponível.
- **FR-002**: O notebook MUST ler as credenciais do broker dos segredos do Colab, nunca de células de
  código.
- **FR-003**: O notebook MUST encontrar as câmeras na pasta do Drive (`<pasta>/<camera>/video.mp4` ou
  `<pasta>/<camera>.mp4`) e copiá-las para o disco local antes de processar.
- **FR-004**: O notebook MUST mostrar uma prévia das detecções num frame de cada câmera antes de
  publicar.
- **FR-005**: O notebook MUST publicar continuamente (vídeos em loop) seguindo o contrato v2 e
  respeitar pausar/retomar.
- **FR-006**: O notebook SHOULD oferecer o download opcional da `scene_071` para o Drive.
- **FR-007**: O repositório MUST ter um script de implantação do backend e um passo a passo da nuvem
  (Firebase, Firestore, Auth, segredos, permissões), sem nenhuma credencial versionada.

### Key Entities

Reusa as da feature 001 (loja, câmera, sessão, status, comando).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Da abertura do notebook até a primeira detecção publicada: ≤ 5 min (fora o download).
- **SC-002**: Com GPU T4, 4 câmeras a 5 fps sem atraso acumulado (latência p95 do detector < 200 ms).
- **SC-003**: Um operador implanta o backend seguindo o passo a passo em ≤ 30 min.

## Assumptions

- O repositório é público no GitHub, e o notebook clona o ramo informado (padrão `main`, que precisa
  ter este código mesclado).
- O broker EMQX já existe, com usuários distintos para a loja e para o backend (testado).
- A CLI do `gcloud` roda na máquina do operador; o deploy não é feito por este repositório
  automaticamente.
