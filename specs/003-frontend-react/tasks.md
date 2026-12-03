# Tasks: Site React (VIZORA)

**Input**: `specs/003-frontend-react/` (spec.md, plan.md, contracts/api-config.md)

## Phase 1: Setup

- [x] T001 Criar `frontend/` (Vite + React + TS): `package.json`, `tsconfig.json`, `vite.config.ts`,
  `index.html` com as fontes Montserrat e Roboto, `.env.example` (`VITE_API_URL`,
  `VITE_FIREBASE_*`).
- [x] T002 [P] `frontend/firebase.json` (hosting `dist`, rewrite SPA, cache dos assets),
  `firestore.rules` (nega tudo), `.firebaserc.example`.

## Phase 2: Foundational

- [x] T003 Backend: `GET/PUT /config` e `GET /imagens` em `src/varejo_cv/backend/api.py` e
  `estado.py`, com testes em `tests/test_backend_api.py`. Corrigir a substituição de zonas no
  `RepositorioFirestore`.
- [x] T004 `frontend/src/estilos.css` com os tokens VIZORA (cores, tipografia, cartões, menu, selos
  ok/aviso/erro, tabelas, botões ≥ 44 px, responsivo).
- [x] T005 `frontend/src/auth.tsx` (Firebase Auth se `VITE_FIREBASE_API_KEY`, senão modo local) e
  `frontend/src/api.ts` (fetch com ID token, erros com `detail`, tipos do contrato).
- [x] T006 `frontend/src/loja.tsx` (loja e período selecionados) e `frontend/src/formato.ts`.
- [x] T007 Componentes `Layout` (menu lateral VIZORA, seletor de loja, selo online/offline), `Logo`,
  `Cartao`, `SeloStatus`, `PlantaCanvas` (imagem da planta, zonas, heatmap, pessoas, rastros) e
  `GraficoOcupacao`.

## Phase 3: US1 - Entrar e ao vivo (P1)

- [x] T008 [US1] `paginas/Entrar.tsx` e o roteamento protegido em `App.tsx`.
- [x] T009 [US1] `paginas/AoVivo.tsx`: planta com pessoas a cada 1 s, contagem, pausar e retomar.

## Phase 4: US2 - Visão geral (P1)

- [x] T010 [US2] `paginas/Visao.tsx`: seletor de período, 6 KPIs, mapa de calor, ocupação e top
  zonas.

## Phase 5: US4 - Saúde do sistema (P1)

- [x] T011 [US4] `paginas/Sistema.tsx`: cartões de estado, gráfico de CPU/GPU/fps (histórico),
  câmeras e o erro em destaque.

## Phase 6: US5 - Câmeras e configurações (P1)

- [x] T012 [US5] `paginas/Cameras.tsx`: miniaturas, calibrada, ativa e upload.
- [x] T013 [US5] `paginas/Configuracoes.tsx`: parâmetros com faixas.

## Phase 7: US3 - Zonas (P2)

- [x] T014 [US3] `paginas/Zonas.tsx`: planta com zonas e conversão, barras, tabela completa e
  editor.

## Phase 8: US6 - Página inicial (P3)

- [x] T015 [US6] `paginas/Inicio.tsx`: hero VIZORA, faixa de diferenciais, como funciona e
  "Entrar".

## Phase 9: Polish

- [x] T016 `npm run build` sem erros; validar contra o backend local (quickstart) em 1280 e 390 px.
- [x] T017 `frontend/README.md`; atualizar `README.md`, `CLAUDE.md` e `docs/roadmap.md`; CORS do
  backend local para `http://localhost:5173`.
