# Contrato: rotas novas da API para o site

As rotas complementam [`../../001-backend-ingestao-loja/contracts/api.md`](../../001-backend-ingestao-loja/contracts/api.md).
Todas exigem `Authorization: Bearer <ID token>` quando `auth.modo: firebase`.

## `GET /api/lojas/{loja}/config`

```json
{
  "loja": "scene_071", "versao": "a1b2c3d4", "limites": [0, 20, 0, 12],
  "zonas": {"Entrada": [0, 6, 0, 6]}, "zonas_personalizadas": true,
  "parametros": {"fusao_dist_m": 1.0, "vel_parado_m_s": 0.3},
  "faixas": {"fusao_dist_m": {"min": 0.2, "max": 3.0}},
  "cameras": [{"cam_id": "camera_0644", "ativa": true, "calibrada": true, "origem_calibracao": "upload",
               "formato_calibracao": "nvidia", "calibracao_ts": 1796313989.8, "resolucao": [1920, 1080],
               "canal": 1, "na_cena": true}],
  "simulacao": {"ligada": true}
}
```

## `PUT /api/lojas/{loja}/config`

Corpo, com todos os campos opcionais:
- `zonas`: `{nome: [x0, x1, y0, y1]}`;
- `restaurar_zonas`: `true` volta ao padrão (YAML ou grade automática);
- `parametros`: `{nome: valor}`, dentro de `faixas`;
- `cameras`: `{cam_id: {ativa: bool}}`.

Retorna o mesmo formato do `GET`. Valores inválidos retornam `422` com `detail` legível.

## `GET /api/lojas/{loja}/imagens`

`{planta_jpg_b64, limites, cameras: {cam_id: jpg_b64}}`. As imagens de câmera ficam só na memória
(última cena) e saem `{}` depois de um reinício do backend até a próxima sessão.
