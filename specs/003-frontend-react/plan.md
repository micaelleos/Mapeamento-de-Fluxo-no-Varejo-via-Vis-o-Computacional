# Implementation Plan: Site React (VIZORA)

**Branch**: `003-frontend-react` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

## Summary

SPA em Vite + React + TypeScript dentro de `frontend/`, com:
- React Router;
- TanStack Query (polling e cache);
- Firebase JS SDK, usado só para Auth;
- CSS próprio com os tokens do design VIZORA, sem biblioteca de UI.

A planta é um `<canvas>`, com camadas para imagem, zonas, mapa de calor, pessoas e rastros. Os
gráficos são SVG simples, como no design.

O backend ganha três rotas: `GET/PUT /config` e `GET /imagens`. Com isso, o site não acessa o
Firestore (decisão: um caminho de dados só; regras negam tudo; o modo local funciona sem Firebase).

## Technical Context

**Language/Version**: TypeScript 5, React 18, Node ≥ 20

**Primary Dependencies**: `react-router-dom`, `@tanstack/react-query`, `firebase` (auth)

**Testing**: `tsc --noEmit` + `vite build`. A validação manual é o quickstart contra o backend
local. As rotas novas do backend têm testes em pytest.

**Target Platform**: Firebase Hosting (estático)

**Constraints**:
- O site não usa segredos. A configuração web do Firebase é pública por natureza e entra por
  `VITE_FIREBASE_*`.
- A URL do backend vem de `VITE_API_URL`.

## Constitution Check

| Princípio | Avaliação | Status |
|---|---|---|
| I. Simplicidade | 3 dependências de runtime; sem biblioteca de UI nem de gráficos | ✅ |
| II. Demo em qualquer máquina | O modo local roda sem Firebase, contra `backend_local.yaml` | ✅ |
| III. Planta em metros | O canvas converte metros em pixels com `limites` | ✅ |
| IV. Privacidade e segredos | Imagens só para usuários autenticados; regras do Firestore fechadas | ✅ |

## Project Structure

```text
frontend/
├── index.html, package.json, tsconfig.json, vite.config.ts, .env.example
├── firebase.json, .firebaserc.example, firestore.rules, README.md
└── src/
    ├── main.tsx, App.tsx (rotas), estilos.css (tokens VIZORA)
    ├── api.ts (fetch com token, tipos), auth.tsx (Firebase ou modo local)
    ├── formato.ts (números/tempos em pt-BR), loja.tsx (loja e período selecionados)
    ├── componentes/ Layout, Logo, Cartao, PlantaCanvas, GraficoOcupacao, SeloStatus, Tabela
    └── paginas/ Inicio, Entrar, Visao, AoVivo, Zonas, Sistema, Cameras, Configuracoes
```

## Complexity Tracking

| Desvio do roadmap | Motivo |
|---|---|
| O cliente não lê nem escreve no Firestore (o roadmap previa a config direto pelo SDK) | Um caminho só, validação no servidor, modo local sem Firebase, regras triviais |
