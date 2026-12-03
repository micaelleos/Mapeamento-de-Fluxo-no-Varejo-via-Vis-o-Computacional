# Contrato MQTT: loja ⇄ backend

- **Broker:** EMQX Serverless, TLS na porta 8883. Localmente: mosquitto ou amqtt na 1883, sem TLS.
- **Tópico base:** `varejo` (`saida.mqtt.topico_base`).
- **Payload:** JSON UTF-8 compacto. Toda mensagem leva `"v": 2` (versão do contrato); o backend
  ignora versões desconhecidas e registra um aviso.

| Tópico | Publica | Assina | QoS | Retido | Frequência |
|---|---|---|---|---|---|
| `varejo/{loja}/deteccoes` | loja | backend | 1 | não | 1 por instante processado |
| `varejo/{loja}/cena` | loja | backend | 1 | sim | início de cada sessão |
| `varejo/{loja}/status` | loja | backend | 0 | não | a cada 5 s (também pausada) |
| `varejo/{loja}/conexao` | loja (+ Last Will) | backend | 1 | sim | ao conectar / ao cair |
| `varejo/{loja}/comando` | backend | loja | 1 | sim | a cada mudança |

Permissões sugeridas no EMQX:
- `colab`: publish em `varejo/+/deteccoes|cena|status|conexao`; subscribe em `varejo/+/comando`.
- `backend`: subscribe em `varejo/#`; publish em `varejo/+/comando`.

## `deteccoes`

```json
{"v": 2, "sessao": 1764770000123, "ts": 1764770012.5,
 "cams": ["camera_0644", "camera_0645"],
 "d": [["camera_0644", 512.3, 701.0, 0.87, 0], ["camera_0645", 90.1, 433.8, 0.66, 1]],
 "lat_ms": 41.2}
```

- `cams`: câmeras com frame neste instante, mesmo que sem detecções.
- `d`: `[cam_id, pe_x, pe_y, conf, pe_cortado]`. Pés em pixels da resolução **real** do frame
  (a informada na `cena`). `pe_cortado` é 0 ou 1.
- `lat_ms`: latência do YOLO no instante.
- **Regra do backend:** descarta a mensagem se `sessao < sessao_atual`, ou se
  `sessao == sessao_atual` e `ts <= ultimo_ts`.

## `cena`

```json
{"v": 2, "sessao": 1764770000123, "ts": 1764770000.2,
 "cameras": [{"cam_id": "camera_0644", "w": 1920, "h": 1080, "canal": 1,
              "jpg_b64": "<JPEG, lado maior ≤ 640 px, qualidade 70>"}]}
```

- Fica retida: um backend que reinicia recebe a cena da sessão atual.
- `w` e `h` são a resolução real do vídeo, usada para escalar a calibração.
- O JPEG serve só para montar a planta.
- Tamanho esperado: ≤ ~250 KB para 4 câmeras.

## `status`

```json
{"v": 2, "sessao": 1764770000123, "ts": 1764770030.0,
 "estado": "processando", "erro": null,
 "uptime_s": 312.4, "versao": "0.2.0", "modelo": "yolo11s.pt", "dispositivo": "cuda:0",
 "fps": 4.9, "lat_ms_media": 38.0, "lat_ms_p95": 55.1, "instantes": 1480,
 "cameras": {"camera_0644": {"fps": 4.9, "frames": 1480, "conectada": true}},
 "pendentes": 0,
 "recursos": {"cpu_pct": 37.5, "ram_pct": 41.0, "gpu_nome": "Tesla T4",
              "gpu_pct": 62.0, "gpu_mem_pct": 23.4}}
```

- `estado`: `preparando | processando | pausada | erro`.
- `sessao` é `null` quando pausada antes de qualquer sessão.
- `fps`, `lat_*` e `cameras` cobrem os últimos 30 s.
- Campos de GPU são `null` sem GPU ou sem `nvidia-ml-py`.

## `conexao`

Payload em texto simples: `online` ou `offline`.
- Last Will: `offline`, retido, QoS 1, registrado antes do `connect`.
- Ao conectar: `online`, retido.
- Ao encerrar normalmente: `offline`, retido, antes do `disconnect`.

## `comando`

```json
{"v": 2, "ligada": true, "ts": 1764770000.0}
```

- Retido: a loja recebe o último comando assim que assina, inclusive ao iniciar.
- Sem comando retido, a loja assume `ligada=true`.
- `ligada=false` encerra a sessão corrente e deixa a loja em `pausada`.
- `ligada=true` abre uma nova sessão, se a loja não estiver processando.

## Mensagens legadas (v1)

`instante`, `status` v1 e `cena` v1 continuam publicadas só pelo `varejo-processador` legado
(perfil `legado` do compose). O backend novo ignora o tópico `instante`.
