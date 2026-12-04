# Contrato HTTP: API do backend

- Base: `/`. JSON UTF-8.
- Erros: `{"detail": "<mensagem em português>"}`.
- Autenticação em toda rota `/api/*`: `Authorization: Bearer <Firebase ID token>`.
  - Token ausente ou inválido → **401**.
  - Loja desconhecida → **404**.
- Com `auth.modo=desligado` (só permitido com armazenamento em memória), as rotas aceitam qualquer
  requisição.

## `GET /health`

Sem autenticação. Retorna **200**:

```json
{"ok": true, "mqtt_conectado": true, "armazenamento": "firestore", "versao": "0.2.0"}
```

## `GET /api/lojas/{loja}/ao-vivo`

Retorna **200**:

```json
{"ts": 1764770031.5, "sessao": 1764770000123,
 "pessoas": [{"id": 17, "x": 4.21, "y": 7.80, "n_cameras": 2}],
 "trilhas": {"17": [[1764770022.0, 3.9, 7.5], [1764770031.5, 4.21, 7.80]]},
 "limites": [0, 20, 0, 12]}
```

- `trilhas` cobre os últimos 10 s por pessoa.
- Sem sessão ativa: `pessoas: []` e `ts: null`.

## `GET /api/lojas/{loja}/status`

Retorna **200**:

```json
{"online": true, "ultimo_contato_s": 2.1,
 "atual": {"...": "última mensagem status completa (contracts/mqtt.md)"},
 "historico": [{"ts": 1764769131.0, "fps": 4.8, "lat_ms_p95": 57.0,
                "gpu_pct": 60.0, "cpu_pct": 35.0, "ram_pct": 40.0}]}
```

- `historico` cobre 15 min, com até 180 amostras.
- Depois de um reinício do backend, `atual` vem de `status_loja` no Firestore até chegar um status
  novo.
- `online=false` se `conexao=offline` ou se passaram mais de 15 s sem status.

## `GET /api/lojas/{loja}/analise?minutos={15|60|360|1440}[&ate={epoch}]`

- `minutos` fora da lista → **422**.
- `ate` tem como padrão o instante atual.

Retorna **200**:

```json
{"de": 1764769131.0, "ate": 1764770031.0, "config_versao": "a91f03",
 "kpis": {"visitantes_unicos": 42, "ocupacao_agora": 5, "ocupacao_media": 4.3, "ocupacao_pico": 9,
          "tempo_medio_na_cena_s": 81.0, "dwell_medio_s": 12.4, "taxa_engajamento": 0.38,
          "eventos_permanencia": 25, "distancia_media_m": 14.2, "velocidade_media_m_s": 0.8},
 "por_zona": [{"zona": "Entrada", "visitantes": 40, "engajados": 6, "conversao_parada": 0.15,
               "tempo_total_s": 512.0, "tempo_medio_por_visitante_s": 12.8}],
 "ocupacao_serie": {"freq": "10s", "ts": [1764769131.0], "pessoas": [4.2]},
 "heatmap": {"res_m": 0.25, "extent": [0, 20, 0, 12], "unidade": "pessoa·s/m²",
             "grade": [[0.0, 0.1]], "max": 3.7},
 "heatmap_transito": {"res_m": 0.25, "extent": [0, 20, 0, 12], "unidade": "pessoa·s/m²",
                      "grade": [[0.0, 0.1]], "max": 2.1},
 "heatmap_permanencia": {"res_m": 0.25, "extent": [0, 20, 0, 12], "unidade": "pessoa·s/m²",
                         "grade": [[0.0, 0.0]], "max": 3.2}}
```

- `kpis` vem de `analytics.calcular_kpis`, com o mesmo tratamento do `dashboard/app.py`.
- `ocupacao_*` vem de `instantes`.
- `heatmap.grade` tem a linha 0 em y mínimo, e os valores são arredondados com 3 casas.
- `heatmap` é a ocupação total. `heatmap_transito` usa só os pontos andando e `heatmap_permanencia`
  só os pontos em parada (`analytics.classificar_permanencia`), as mesmas três visões do
  `dashboard/app.py`. As três têm o mesmo `extent`, e trânsito + permanência = total.
  Sem limites da cena, as três vêm `null`.
- Período sem dados: KPIs zerados, listas vazias e grade de zeros.
- Cache de 30 s por `(loja, minutos, config_versao)`.

## `POST /api/lojas/{loja}/simulacao`

Corpo: `{"ligada": false}`.
- Grava em `lojas/{loja}.simulacao`.
- Publica `varejo/{loja}/comando` retido.

Retorna **200** com `{"ligada": false, "publicado": true}`. Se o broker estiver desconectado, retorna
**503** e não grava.

## `POST /api/lojas/{loja}/cameras/{cam_id}/calibracao`

`multipart/form-data`, com o campo `arquivo` (JSON, ≤ 2 MB). Formatos aceitos:
- **homografia:** `{"cam_id", "largura", "altura", "H_img2piso": [[…],[…],[…]]}`, saída de
  `scripts/calibrar_homografia.py`;
- **nvidia:** `{"sensors": [...]}`; o backend usa o sensor cujo id normalizado é `cam_id`.

Respostas:
- **200** `{"cam_id": "camera_0644", "formato_origem": "nvidia", "largura": 1920, "altura": 1080,
  "aplicada": true}`. Salva e recarrega a projeção e a planta (se houver cena).
- **422** `{"detail": "..."}`, com motivos como:
  - JSON inválido;
  - formato não reconhecido;
  - a câmera não está no arquivo;
  - o `cam_id` do arquivo é diferente do da URL;
  - H não é 3×3 ou é singular;
  - a projeção do centro da imagem fica atrás da câmera.

  A calibração anterior continua em uso.

## Escrita direta no Firestore pelo site (não passa pela API)

O site pode escrever em `lojas/{loja}`: `zonas`, `parametros`, `cameras.{id}.ativa` e `nome`. O
backend observa essas mudanças (`on_snapshot`), recalcula `config_versao` (um hash, não persistido) e
aplica sem reinício.

As regras do Firestore (`frontend/firestore.rules`, feature seguinte) permitem essa escrita só a
usuários autenticados e só nesses campos. A subcoleção `minutos` fica fechada para o cliente.

## Rotas adicionadas na feature 003

`GET/PUT /api/lojas/{loja}/config` e `GET /api/lojas/{loja}/imagens`: veja
[`specs/003-frontend-react/contracts/api-config.md`](../../003-frontend-react/contracts/api-config.md).
