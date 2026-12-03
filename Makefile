# Deploy e atalhos do projeto. Configuração do deploy em deploy/env (copie de deploy/env.exemplo).
#   make ajuda
# Passo a passo completo e pré-requisitos (projeto Firebase, Firestore, Auth): deploy/README.md

-include deploy/env
export

REGIAO  ?= southamerica-east1
SERVICO ?= varejo-backend

.PHONY: ajuda checar segredos permissoes deploy-backend url-backend deploy-frontend deploy primeiro-deploy \
        pausar-backend religar-backend logs-backend testes local

ajuda: ## Lista os comandos
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-18s %s\n", $$1, $$2}'

checar: ## Confere ferramentas e deploy/env
	@test -f deploy/env || { echo "Crie deploy/env: cp deploy/env.exemplo deploy/env"; exit 1; }
	@test -n "$(PROJETO)" && test "$(PROJETO)" != "meu-projeto-firebase" || { echo "Defina PROJETO em deploy/env"; exit 1; }
	@command -v gcloud >/dev/null || { echo "Instale a CLI gcloud"; exit 1; }
	@command -v firebase >/dev/null || echo "Aviso: CLI firebase ausente (npm i -g firebase-tools) — necessária para deploy-frontend"
	@echo "ok: projeto $(PROJETO), região $(REGIAO), serviço $(SERVICO)"

segredos: checar ## Grava host/usuário/senha do broker (do .env, usuário do BACKEND) no Secret Manager
	bash deploy/segredos.sh

permissoes: checar ## Dá à conta do Cloud Run acesso ao Firestore e aos segredos
	@# a conta de serviço padrão (usada pelo Cloud Run) só existe depois de ativar a API do Compute
	gcloud services enable compute.googleapis.com run.googleapis.com --project $(PROJETO)
	@NUM=$$(gcloud projects describe $(PROJETO) --format='value(projectNumber)'); \
	SA="$$NUM-compute@developer.gserviceaccount.com"; \
	for papel in roles/datastore.user roles/secretmanager.secretAccessor; do \
	  gcloud projects add-iam-policy-binding $(PROJETO) --member="serviceAccount:$$SA" --role=$$papel --condition=None >/dev/null && echo "$$papel → $$SA"; \
	done

deploy-backend: checar ## Build + deploy do backend no Cloud Run (1 instância fixa)
	bash deploy/cloud_run.sh

url-backend: ## Mostra a URL do backend
	@gcloud run services describe $(SERVICO) --project $(PROJETO) --region $(REGIAO) --format 'value(status.url)'

deploy-frontend: checar ## Build do site apontando para o backend + Firebase Hosting e regras
	@test -f frontend/.env.production || { echo "Crie frontend/.env.production com VITE_FIREBASE_* (veja frontend/.env.example)"; exit 1; }
	cd frontend && npm ci && \
	  VITE_API_URL=$$(gcloud run services describe $(SERVICO) --project $(PROJETO) --region $(REGIAO) --format 'value(status.url)') \
	  npm run build && \
	  firebase deploy --project $(PROJETO) --only hosting,firestore:rules
	@echo "Site: https://$(PROJETO).web.app"

deploy: deploy-backend deploy-frontend ## Backend + site

primeiro-deploy: segredos permissoes deploy ## Primeira vez: segredos, permissões, backend e site

pausar-backend: checar ## Para de cobrar a instância fixa (min-instances 0)
	gcloud run services update $(SERVICO) --project $(PROJETO) --region $(REGIAO) --min-instances 0

religar-backend: checar ## Volta a 1 instância sempre ligada
	gcloud run services update $(SERVICO) --project $(PROJETO) --region $(REGIAO) --min-instances 1

logs-backend: ## Últimos logs do backend
	gcloud run services logs read $(SERVICO) --project $(PROJETO) --region $(REGIAO) --limit 100

testes: ## pytest + checagem de tipos/build do site
	pytest -q
	cd frontend && npm run build

local: ## Tudo local sem nuvem (docker compose): broker + backend :8080 + loja simulada
	docker compose up --build
