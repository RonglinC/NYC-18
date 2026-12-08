resource "google_artifact_registry_repository" "repo" {
  project       = var.project_id
  location      = var.region
  repository_id = "nyc18-repo"
  description   = "Container images for NYC-18 Track 3 Supply-Chain Social Security"
  format        = "DOCKER"
  depends_on    = [google_project_service.apis]
}

resource "google_cloud_run_v2_service" "app" {
  count               = var.image_uri != "" ? 1 : 0
  project             = var.project_id
  name                = "nyc18-social-security"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account = google_service_account.app_sa.email
    timeout         = "120s"

    scaling {
      min_instance_count = 1
      max_instance_count = 4
    }

    containers {
      image = var.image_uri

      resources {
        limits = {
          cpu    = "1"
          memory = "1Gi"
        }
      }

      env {
        name  = "GOOGLE_GENAI_USE_VERTEXAI"
        value = "TRUE"
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = var.region
      }
      env {
        name  = "DATASET"
        value = var.dataset_id
      }
      env {
        name  = "GRAPH_NAME"
        value = var.graph_name
      }
      env {
        name  = "DEFAULT_BUDGET_USD"
        value = tostring(var.default_budget_usd)
      }
      env {
        name  = "ENABLE_BIGQUERY_MCP"
        value = "true"
      }
      env {
        name  = "ENABLE_BQ_PERSISTENT_CACHE"
        value = "true"
      }
      env {
        name  = "ADK_MODEL"
        value = "gemini-2.5-pro"
      }
    }
  }

  depends_on = [
    google_project_service.apis,
    terraform_data.enable_bq_mcp,
    google_project_iam_member.app_sa_roles,
    google_bigquery_table.agent_query_cache,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "public_invoker" {
  count    = var.image_uri != "" ? 1 : 0
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.app[0].name
  role     = "roles/run.invoker"
  member   = "allUsers"
}
