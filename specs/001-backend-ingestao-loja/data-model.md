# Data Model: 001-backend-ingestao-loja

Coordenadas na planta em metros. Tempos em segundos epoch (UTC). IDs de câmera normalizados
`camera_NNNN` (`calibracao.normalizar_cam_id`).

## Persistido (Firestore / `RepositorioMemoria`)

### Loja: `lojas/{loja}`

| Campo | Tipo | Regra / origem |
|---|---|---|
| `nome` | string | padrão = id da loja |
| `limites` | [xmin, xmax, ymin, ymax] | calculado em `preparar_cena`; xmin < xmax, ymin < ymax |
| `planta_jpg_b64` | string | mosaico de topo; ≤ 300 KB |
| `zonas` | map nome → [x0, x1, y0, y1] | editável pelo site; vazio ou `"auto"` = grade 3×2 (`zonas_em_grade`); x0 < x1, y0 < y1 |
| `parametros` | map | `fusao_dist_m` (0.2–3), `vel_parado_m_s` (0.05–2), `permanencia_min_s` (0.5–60), `janela_vel_s` (0.5–10), `min_pontos_trilha` (1–50), `res_grade_m` (0.1–1), `sigma_m` (0–2); padrões de `config.PADRAO` |
| `cameras` | map cam_id → Câmera | veja abaixo |
| `simulacao` | {`ligada`: bool, `atualizado_ts`: number} | escrito por `POST /simulacao`; padrão `ligada=true` |
| `status_loja` | Resumo de status | gravado pelo backend a cada 60 s |

### Câmera: `lojas/{loja}.cameras.{cam_id}`

| Campo | Tipo | Regra |
|---|---|---|
| `ativa` | bool | padrão `true`; inativa ⇒ detecções ignoradas (FR-010) |
| `calibracao` | {`formato`:"homografia", `H_img2piso`: number[9] (linha a linha), `largura`, `altura`, `origem`:"upload"\|"config", `enviado_ts`} ou ausente | H inversível; largura e altura > 0; centro da imagem projeta com w > 0 |
| `resolucao` | [w, h] | da última `cena` |

O array é achatado (9 números) porque o Firestore não aceita arrays aninhados.

### Minuto de dados: `lojas/{loja}/minutos/{AAAAMMDDhhmm}_{sessao}`

| Campo | Tipo | Regra |
|---|---|---|
| `inicio_ts` | number | início do minuto (UTC); indexado para consulta por intervalo |
| `sessao` | int | sessão da loja |
| `pontos` | number[] | achatado `[ts, track_id, x_m, y_m, …]`, tamanho múltiplo de 4 |
| `instantes` | number[] | achatado `[ts, n_pessoas, n_det, …]`, tamanho múltiplo de 3 |

- Documento ≤ 1 MB (~10 pessoas × 5 fps × 60 s ≈ 3.000 pontos ≈ 50 KB).
- Na análise, `track_id_global = sessao * 100000 + track_id`.
- O cliente não tem acesso aos minutos; só o backend.

### Resumo de status: `lojas/{loja}.status_loja`

`{ts, online, estado, erro, fps, lat_ms_p95, sessao, modelo, versao}`

## Em memória (backend)

- **Estado da loja:**
  - `sessao_atual`, `ultimo_ts`, `processador` (rastreador e calibrações escaladas), `frames_cena`;
  - `ao_vivo`: pessoas atuais e trilhas dos últimos 10 s;
  - `fila_pre_cena` (≤ 50 instantes);
  - `buffer_minuto`.
- **Status:**
  - `ultimo` (mensagem `status` completa) e `historico`: `deque(maxlen=180)` de
    `{ts, fps, lat_ms_p95, gpu_pct, cpu_pct, ram_pct}`;
  - `conexao` ("online" | "offline") e `ultimo_contato_ts`.
- **Versão da config:** `config_versao`, um hash curto de `zonas` + `parametros` + `cameras`,
  recalculado a cada snapshot. Não é persistido, para evitar que a escrita do backend gere um novo
  `on_snapshot` em loop.
- **Cache de análise:** `(loja, minutos, config_versao) → (resultado, criado_ts)`, válido por 30 s.

## Mensagens (transitórias)

Formatos em `contracts/mqtt.md`:
- **Detecção:** `[cam_id, pe_x, pe_y, conf, pe_cortado]`, em pixels da resolução real do frame.
- **Sessão:** um id inteiro crescente (`int(time.time()*1000)` no início da sessão).

## Transições de estado

**Estado do servidor da loja** (campo `estado` do `status`):

```
            iniciar
              │
              ▼
        ┌──────────┐  comando ligada=false  ┌─────────┐
        │preparando│ ─────────────────────► │ pausada │
        └────┬─────┘                        └────┬────┘
   cena ok   │    ▲  comando ligada=true (nova sessão)│
             ▼    └─────────────────────────────────┘
        ┌────────────┐ ligada=false ┌─────────┐
        │processando │ ───────────► │ pausada │
        └─────┬──────┘              └─────────┘
              │ exceção na fonte/detector
              ▼
          ┌──────┐   após 10 s, tenta nova sessão se ligada=true
          │ erro │ ─────────────────────────────────────────► preparando
          └──────┘
```

**Visto pelo backend:**
- online ⇄ offline: offline se `conexao=="offline"` ou mais de 15 s sem `status`; online ao receber
  `status` ou `conexao=="online"`.
- Sessão nova (id maior que o atual): zera o rastreador, o `ultimo_ts` e o ao vivo, grava o buffer do
  minuto da sessão anterior e espera a `cena` da nova sessão.
