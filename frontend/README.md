# Frontend (VIZORA)

Site React (Vite + TypeScript) que substitui o Streamlit. O visual segue o design em
[`docs/design-frontend/`](../docs/design-frontend/).

| Rota | Tela |
|---|---|
| `/` | página inicial (hero, problema, como funciona, privacidade) |
| `/entrar` | login por e-mail e senha (Firebase Auth) |
| `/app` | Visão geral: KPIs, mapa de calor, ocupação, top zonas (15 min / 1 h / 6 h / 24 h) |
| `/app/ao-vivo` | pessoas e rastros na planta a cada 1 s, com **Pausar/Retomar** |
| `/app/zonas` | zonas sobre a planta, conversão de parada e o **editor de zonas** |
| `/app/sistema` | saúde do servidor da loja: estado, latência, fila, câmeras e CPU/RAM/GPU |
| `/app/cameras` | imagem de cada câmera, **upload do JSON de calibração**, ativar/desativar |
| `/app/configuracoes` | parâmetros de análise, validados nas faixas do backend |

Todos os dados vêm da API do backend, enviando o ID token do Firebase. O site não acessa o
Firestore, e `firestore.rules` nega tudo ao cliente.

## Rodar localmente (sem Firebase)

```bash
# terminal 1: broker + backend + loja simulada (raiz do repositório)
amqtt &  varejo-backend --config configs/backend_local.yaml &  varejo-loja --config servidor_loja/config_exemplo.yaml
# terminal 2
cd frontend && npm install && npm run dev        # http://localhost:5173
```

Sem `VITE_FIREBASE_API_KEY`, o site entra em **modo local**: não há login, e ele fala com o backend
local (`auth.modo: desligado`).

## Produção (Firebase Hosting)

1. Copie `.env.example` para `.env.production` e preencha:
   - `VITE_API_URL`: a URL do Cloud Run;
   - `VITE_FIREBASE_*`: em *Console → Configurações do projeto → Seus apps → Web*.

   A configuração web do Firebase não é segredo, mas fica fora do git.
2. Copie `.firebaserc.example` para `.firebaserc` com o id do projeto.
3. Rode `npm install -g firebase-tools && firebase login`.
4. Rode `npm run deploy`. Ele faz o build e publica o Hosting e as regras do Firestore.
5. Coloque a URL do Hosting (`https://PROJETO.web.app`) em `CORS_ORIGENS` do backend
   (`deploy/env`) e refaça o deploy do backend.
