resource "google_service_account" "app_sa" {
  account_id   = "nyc18-social-security-sa"
  display_name = "NYC-18 Track 3 Supply-Chain Social Security Cloud Run SA"
  project      = var.project_id
  depends_on   = [google_project_service.apis]
}

locals {
  # Dual-layer security for BigQuery Built-in MCP (`roles/mcp.toolUser` + BigQuery roles) + Vertex AI
  app_sa_roles = toset([
    "roles/mcp.toolUser",
    "roles/bigquery.jobUser",
    "roles/bigquery.dataEditor",
    "roles/aiplatform.user",
  ])
}

resource "google_project_iam_member" "app_sa_roles" {
  for_each = local.app_sa_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.app_sa.email}"
}
