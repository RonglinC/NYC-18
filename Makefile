PROJECT_ID ?= $(shell gcloud config get-value project)
REGION ?= us-central1
TAG ?= $(shell git rev-parse --short HEAD)
IMAGE_URI := $(REGION)-docker.pkg.dev/$(PROJECT_ID)/nyc18-repo/social-security:$(TAG)

.PHONY: dev test tf-validate tf-bootstrap deploy verify

dev:
	PROMPT_HOT_RELOAD=true PORT=8080 .venv/bin/python frontend/server.py

test:
	.venv/bin/pytest tests/ -v

tf-validate:
	terraform -chdir=infra/terraform init -backend=false
	terraform -chdir=infra/terraform fmt -check
	terraform -chdir=infra/terraform validate

tf-bootstrap:
	terraform -chdir=infra/terraform init
	terraform -chdir=infra/terraform apply -auto-approve \
		-var="project_id=$(PROJECT_ID)" \
		-var="region=$(REGION)" \
		-var="default_budget_usd=150000"

deploy:
	gcloud builds submit --tag "$(IMAGE_URI)" --project="$(PROJECT_ID)" .
	gcloud run deploy nyc18-social-security \
		--image "$(IMAGE_URI)" \
		--platform managed \
		--region "$(REGION)" \
		--project "$(PROJECT_ID)" \
		--allow-unauthenticated \
		--min-instances 1 \
		--set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_PROJECT=$(PROJECT_ID),GOOGLE_CLOUD_LOCATION=$(REGION),ADK_MODEL=gemini-2.5-pro"
	@echo "Live URL: $$(gcloud run services describe nyc18-social-security --region $(REGION) --project $(PROJECT_ID) --format='value(status.url)')"

verify:
	@APP_URL=$$(terraform -chdir=infra/terraform output -raw service_url); \
	echo "Verifying $$APP_URL ..."; \
	curl -fsS -o /dev/null -w "Dashboard UI (/): %{http_code}\n" "$$APP_URL/"; \
	curl -fsS -o /dev/null -w "Health API:       %{http_code}\n" "$$APP_URL/api/health"; \
	curl -fsS -o /dev/null -w "Stores API:       %{http_code}\n" "$$APP_URL/api/stores?budget_usd=150000"
