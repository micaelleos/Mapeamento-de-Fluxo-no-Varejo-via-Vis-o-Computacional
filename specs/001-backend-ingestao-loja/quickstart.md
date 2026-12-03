# Quickstart: validar a feature 001-backend-ingestao-loja

Roteiro para provar que a feature funciona de ponta a ponta. Os formatos estão em
[contracts/mqtt.md](contracts/mqtt.md) e [contracts/api.md](contracts/api.md), e as entidades em
[data-model.md](data-model.md).

## 0. Pré-requisitos

- Python ≥ 3.10. Não precisa de GPU, dataset ou conta de nuvem para os passos 1–5.
- `pip install -e ".[backend,loja,dev]"`. Com o detector simulado, o `ultralytics` nem é importado.
- Cena sintética: `python -m varejo_cv.sintetico dados/cena_sintetica --duracao 60`.

## 1. Testes automatizados (SC-008, FR-020)

```bash
pytest
```

Esperado: todos os testes passam, incluindo os já existentes e os novos de:
- divisão do `Processador`;
- deduplicação;
- assinante;
- API;
- análise com paridade com o Streamlit;
- calibração.

## 2. Execução local sem Docker

Use três terminais:

```bash
amqtt                                                                         # broker local :1883
varejo-backend --config configs/backend_local.yaml                            # API :8080, memória, auth desligada
varejo-loja --config servidor_loja/config_exemplo.yaml --mqtt-host localhost  # DetectorGT
```

Com Docker, o equivalente é `docker compose up --build`. Os serviços antigos ficam em
`--profile legado`.

## 3. História 1: ao vivo

```bash
curl -s localhost:8080/api/lojas/demo_sintetica/ao-vivo | jq '.pessoas | length'
```

Esperado:
- em até 5 s depois de iniciar a loja, o número é maior que 0;
- repetindo a consulta, as posições `x`/`y` mudam e os `id` se mantêm;
- na cena sintética, o número de pessoas fica perto do gabarito (SC-002).

## 4. História 2: status

```bash
curl -s localhost:8080/api/lojas/demo_sintetica/status | jq '{online, estado: .atual.estado, fps: .atual.fps}'
```

Esperado: `online: true`, `estado: "processando"`.

Encerre a loja com `kill -9`. Em até 15 s, a mesma consulta mostra `online: false` e
`ultimo_contato_s` crescendo (SC-003).

## 5. História 4: pausar e retomar

```bash
curl -s -X POST localhost:8080/api/lojas/demo_sintetica/simulacao -H 'content-type: application/json' -d '{"ligada": false}'
```

Esperado:
- em até 10 s o status mostra `"pausada"` e o ao vivo para de mudar;
- com `{"ligada": true}`, o status mostra `processando` com um novo `sessao` (SC-004);
- reiniciando a loja enquanto está pausada, ela continua pausada.

## 6. História 3: análise por período

Deixe rodar por pelo menos 3 minutos e consulte:

```bash
curl -s 'localhost:8080/api/lojas/demo_sintetica/analise?minutos=15' | jq '.kpis'
```

Esperado:
- KPIs preenchidos;
- `por_zona` com as 5 zonas da config;
- `heatmap.grade` não vazia.

A paridade com o Streamlit (SC-005) é verificada no teste automatizado
`test_analise_paridade_streamlit`.

Persistência (SC-006): repita a consulta com `armazenamento.tipo: firestore` (passo 8) depois de
reiniciar o backend. Os KPIs do período anterior continuam lá.

## 7. História 5: calibração

```bash
curl -s -F arquivo=@dados/cena_sintetica/calibration_2025_format.json \
  localhost:8080/api/lojas/demo_sintetica/cameras/camera_0644/calibracao | jq
echo '{"H_img2piso": [[1,0],[0,1]]}' > /tmp/ruim.json
curl -s -F arquivo=@/tmp/ruim.json localhost:8080/api/lojas/demo_sintetica/cameras/camera_0644/calibracao
```

Esperado:
- o primeiro retorna `200` com `"aplicada": true`;
- o segundo retorna `422` com o motivo, e o ao vivo continua funcionando.

## 8. Com a nuvem (opcional nesta feature)

1. Coloque `GOOGLE_APPLICATION_CREDENTIALS` e as variáveis `MQTT_*` do `.env` (EMQX) no ambiente.
2. Rode `varejo-backend --config configs/backend_nuvem.yaml`, com `armazenamento: firestore` e
   `auth: firebase`.
3. Rode `varejo-loja` apontando para o EMQX (TLS 8883, usuário `colab`).
4. Chame a API com um ID token válido (`Authorization: Bearer …`). Sem token, a resposta é `401`.
5. Confira no console do Firestore os documentos em `lojas/demo_sintetica/minutos/`, cerca de 1 por
   minuto (SC-009).

## Resultado da validação (2026-12-03)

Ambiente: Python 3.14, sem GPU, broker `amqtt` local, `configs/backend_local.yaml` e
`servidor_loja/config_exemplo.yaml` (DetectorGT).

| Passo | Resultado |
|---|---|
| 1. `pytest` | 60 testes passando, incluindo a paridade com o Streamlit (KPIs com diferença ≤ 1%) |
| 3. Ao vivo | 8 pessoas em menos de 8 s; os IDs 1–8 se mantêm entre consultas |
| 4. Status | `online`, `processando`. Com `kill -9` na loja, `online=false` e `conexao=offline` logo na primeira consulta, 7 s depois (o Last Will chegou na hora) |
| 5. Pausar e retomar | `pausada` em menos de 7 s; ao retomar, `processando` com uma sessão nova |
| 6. Análise | KPIs, 5 zonas e mapa de calor 48×80 (16 visitantes = 8 × 2 sessões, porque a retomada abre uma sessão nova) |
| 7. Calibração | upload nvidia → `200`, `aplicada: true`. O caso inválido (`422`) está coberto pelos testes |
| Docker | imagem do backend construída; `/health` responde 200 |

Desvios em relação ao plano:
- A seção de configuração da loja se chama `loja_servidor`, não `loja`, porque `loja` já é o id da loja.
- O passo 8 (nuvem) fica para a feature 002.
