# Constituição — Mapeamento de Fluxo no Varejo via Visão Computacional

## Core Principles

### I. Simplicidade de MVP

- Este é um projeto de pós-graduação, MVP e demonstração. A solução mais simples que funciona na
  demo é a preferida; robustez de produção só entra quando a demo precisar dela.
- Novos serviços, dependências obrigatórias ou camadas de abstração DEVEM ter um motivo concreto
  na funcionalidade atual, não em um cenário futuro hipotético.
- Código provisório ou atalhos são aceitáveis se estiverem marcados (comentário ou nota na spec).

**Justificativa**: o objetivo é mostrar o pipeline funcionando de ponta a ponta, não operar em escala.

### II. A Demo Roda em Qualquer Máquina

- A demo sintética (`docker compose up` ou `scripts/demo_sem_docker.sh`) DEVE continuar
  funcionando sem GPU, sem o dataset `scene_071` e sem hardware de NVR.
- `pytest` DEVE continuar passando com a cena sintética e o `DetectorGT`. Testes novos são
  recomendados para lógica central (geometria, fusão, rastreamento, analytics), não obrigatórios
  para toda mudança.
- Dependências pesadas (YOLO, Streamlit, NVR) ficam em extras opcionais.

**Justificativa**: quem avalia ou contribui com o projeto nem sempre tem GPU ou o dataset.

### III. A Planta em Metros é a Referência

- Fusão, rastreamento e analytics trabalham em coordenadas da planta, em metros, via homografia
  imagem → piso. É isso que mantém o ID ao trocar de câmera e evita contagem duplicada.
- A fusão multicâmera não une duas detecções da mesma câmera.
- Ao mexer em projeção, fusão ou rastreamento, vale conferir o resultado contra o gabarito
  (`ground_truth.py`).

**Justificativa**: é a ideia central do projeto; quebrá-la invalida a demo.

### IV. Privacidade com Bom Senso

- O fluxo principal loja → nuvem continua baseado em metadados (`track_id`, `x`, `y`).
- Imagens, frames ou recortes PODEM sair da loja e aparecer no dashboard quando a funcionalidade
  precisar (ex.: visualizar câmeras, depurar detecções).
- O sistema NÃO DEVE identificar pessoas (reconhecimento facial, biometria, vínculo de `track_id`
  com identidade de cliente).
- Credenciais (NVR, broker, banco) ficam em variáveis de ambiente / `.env`, nunca em YAML,
  código ou commits.

**Justificativa**: a demo precisa ser visual e prática; o limite que importa é não identificar
pessoas nem vazar segredos.

## Restrições Técnicas

- Python ≥ 3.10; pacote `varejo_cv` em `src/`; serviços como console scripts.
- Código, identificadores, comentários, configurações e documentação em português, seguindo o
  vocabulário existente (`fonte`, `instante`, `planta`, `rastreamento`, `loja`).
- Parâmetros ajustáveis têm padrão em `PADRAO` (`config.py`) e são sobrescritos por YAML em
  `configs/`.
- Mudanças no formato de `mensagens.py` atualizam juntos o processador, a ingestão e o dashboard.
- Boas práticas já existentes (caixa de saída MQTT, reconexão RTSP, sincronismo por horário)
  devem ser preservadas quando possível, mas não são requisito para funcionalidades novas.

## Fluxo de Desenvolvimento e Qualidade

- Funcionalidades maiores podem seguir o fluxo Spec Kit (`/speckit-specify` → `/speckit-plan` →
  `/speckit-tasks` → `/speckit-implement`); mudanças pequenas podem ir direto.
- Mudanças entram por branch e pull request para `main`.
- Antes do merge: `pytest` verde e a demo sintética funcionando; README/`CLAUDE.md` atualizados se
  comandos ou configuração mudarem.

## Governance

- Esta constituição orienta as decisões do projeto; a orientação do dia a dia fica em `CLAUDE.md`.
- Emendas são feitas por pull request que altera `.specify/memory/constitution.md` com uma breve
  motivação.
- Versionamento semântico: MAJOR para remover ou redefinir princípio; MINOR para princípio ou seção
  nova; PATCH para ajustes de redação.

**Version**: 2.0.0 | **Ratified**: 2026-12-03 | **Last Amended**: 2026-12-03
