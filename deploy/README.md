# Implantação na nuvem

```
Colab (GPU) ──TLS 8883──► EMQX Serverless ◄──TLS── Cloud Run (backend) ──► Firestore
                                                        ▲
                               Firebase Hosting (React) ┘  ID token do Firebase Auth
```

Leva cerca de 30 minutos na primeira vez. Os comandos usam a CLI `gcloud` (autenticada com
`gcloud auth login`) e, para o site, a CLI `firebase`.

## Atalho: `make`

Depois de criar o projeto Firebase (passo 1) e preencher `deploy/env`, `.env` e
`frontend/.env.production`:

```bash
make checar             # ferramentas e configuração
make primeiro-deploy    # segredos (lidos do .env) + permissões + backend + site
make deploy             # nas próximas vezes: backend + site
make pausar-backend     # economizar fora da demo (religar-backend para voltar)
make ajuda              # todos os comandos
```

`make segredos` lê o host e o usuário/senha **do backend** (`MQTT_USUARIO_BACKEND` e
`MQTT_SENHA_BACKEND`) do `.env` e grava no Secret Manager, sem imprimir nada.
`make deploy-frontend` coloca a URL do Cloud Run em `VITE_API_URL` automaticamente. Os passos
abaixo detalham o que cada comando faz.

## 1. Projeto Firebase / GCP

1. Em <https://console.firebase.google.com>, crie um projeto. Ele já é um projeto GCP.
2. Ative o plano **Blaze**. O Cloud Run exige faturamento; o uso da demo cabe quase todo na cota
   gratuita, mas a instância fixa custa cerca de US$ 1 a 2 por dia.
3. **Firestore**: *Build → Firestore Database → Criar*, em **modo nativo**, região
   `southamerica-east1`.
4. **Authentication**: *Build → Authentication → Sign-in method → E-mail/senha* (ativar).
   Em *Users → Add user*, crie os usuários da demo. Não há cadastro aberto.

## 2. Segredos do broker (Secret Manager)

Use o usuário **do backend** no EMQX, diferente do usuário da loja/Colab:

```bash
gcloud config set project MEU_PROJETO
gcloud services enable secretmanager.googleapis.com
printf '%s' 'xxxx.ala.us-east-1.emqxsl.com' | gcloud secrets create mqtt-host --data-file=-
printf '%s' 'backend'                       | gcloud secrets create mqtt-usuario-backend --data-file=-
read -rs SENHA && printf '%s' "$SENHA"      | gcloud secrets create mqtt-senha-backend --data-file=-
```

`read -rs` evita que a senha fique no histórico do shell. Para trocar um valor depois, use
`gcloud secrets versions add NOME --data-file=-`.

## 3. Permissões da conta de serviço do Cloud Run

Por padrão, o Cloud Run usa a conta de serviço padrão do Compute:

```bash
PROJ_NUM=$(gcloud projects describe MEU_PROJETO --format='value(projectNumber)')
SA="${PROJ_NUM}-compute@developer.gserviceaccount.com"
gcloud projects add-iam-policy-binding MEU_PROJETO --member="serviceAccount:$SA" --role=roles/datastore.user
gcloud projects add-iam-policy-binding MEU_PROJETO --member="serviceAccount:$SA" --role=roles/secretmanager.secretAccessor
```

No Cloud Run, o Firebase Admin usa as credenciais do ambiente; não é preciso arquivo de chave.

## 4. Deploy do backend

```bash
cp deploy/env.exemplo deploy/env      # ajuste PROJETO, LOJA, CORS_ORIGENS (deploy/env é ignorado pelo git)
bash deploy/cloud_run.sh
```

O script faz o seguinte:
- habilita as APIs;
- cria o repositório no Artifact Registry;
- faz o build com `backend/Dockerfile` (Cloud Build);
- faz o deploy com `--min-instances 1 --max-instances 1 --no-cpu-throttling`. São obrigatórios:
  a assinatura MQTT e o rastreador vivem na memória da instância.

Ao final, ele imprime a URL e o `/health`. Com o broker certo, o `/health` mostra
`"mqtt_conectado": true`.

A API aceita chamadas não autenticadas no nível do Cloud Run (`--allow-unauthenticated`), mas as
rotas `/api/*` exigem um ID token do Firebase:

```bash
curl -s "$URL/api/lojas/scene_071/status"     # → 401
```

## 5. Servidor da loja no Colab

Abra [`servidor_loja/colab.ipynb`](../servidor_loja/colab.ipynb) no Colab (*Arquivo → Abrir
notebook → GitHub*, ou faça upload), crie os segredos e execute tudo. Veja o
[`servidor_loja/README.md`](../servidor_loja/README.md).

Em poucos segundos:
- `GET /api/lojas/scene_071/status` (com token) mostra `online: true`;
- o Firestore ganha `lojas/scene_071`;
- os documentos em `minutos/` aparecem cerca de 1 por minuto.

**Calibração**: a loja nova começa sem calibração. Envie o JSON de cada câmera pelo site (tela
Câmeras) ou embarque um arquivo inicial com `CALIBRACAO_ARQUIVO` em `deploy/env`, apontando para
um caminho dentro de `configs/`.

## 6. Frontend

Veja [`frontend/README.md`](../frontend/README.md) (`npm run build && firebase deploy`).

## Desligar e economizar

```bash
gcloud run services update varejo-backend --region southamerica-east1 --min-instances 0   # para de cobrar a instância fixa
gcloud run services update varejo-backend --region southamerica-east1 --min-instances 1   # volta
```

Com `min-instances 0`, o backend só acorda com requisições HTTP. Sem uma requisição, ele não
recebe MQTT: abra o site antes de ligar o Colab.
