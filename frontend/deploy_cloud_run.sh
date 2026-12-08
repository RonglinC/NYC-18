#!/usr/bin/env bash
set -euo pipefail

# One-command Cloud Run deployment for the Track 3 Mission Street Dashboard + ADK Web
# Run from repo root in Google Cloud Shell:
#   bash frontend/deploy_cloud_run.sh

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project)}"
REGION="${REGION:-us-central1}"
SERVICE_NAME="${SERVICE_NAME:-mission-track3-advisor}"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "ERROR: No GCP project set. Run: gcloud config set project YOUR_PROJECT_ID"
  exit 1
fi

echo "Deploying ${SERVICE_NAME} to Cloud Run in project ${PROJECT_ID} (${REGION})..."

gcloud run deploy "${SERVICE_NAME}" \
  --source frontend \
  --project "${PROJECT_ID}" \
  --region "${REGION}" \
  --allow-unauthenticated \
  --min-instances 1 \
  --set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_PROJECT=${PROJECT_ID},GOOGLE_CLOUD_LOCATION=${REGION},ADK_MODEL=gemini-3.8-flash"

echo "Done! Your Track 3 Dashboard (/) and ADK Web (/dev-ui/) are live."
