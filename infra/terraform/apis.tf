locals {
  required_apis = toset([
    "bigquery.googleapis.com",
    "bigqueryreservation.googleapis.com",
    "aiplatform.googleapis.com",
    "run.googleapis.com",
    "cloudbuild.googleapis.com",
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
  ])
}

resource "google_project_service" "apis" {
  for_each           = local.required_apis
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# Enables Google Cloud's BigQuery Built-in Managed MCP Server (https://bigquery.googleapis.com/mcp)
resource "terraform_data" "enable_bq_mcp" {
  depends_on = [google_project_service.apis]

  triggers_replace = {
    project_id = var.project_id
  }

  provisioner "local-exec" {
    command = "gcloud beta services mcp enable bigquery.googleapis.com --project=${var.project_id} --quiet || true"
  }
}
