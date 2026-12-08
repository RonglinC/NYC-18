output "service_url" {
  description = "Live Cloud Run URL for NYC-18 Track 3 Dashboard & ADK Web Debugger"
  value       = length(google_cloud_run_v2_service.app) > 0 ? google_cloud_run_v2_service.app[0].uri : ""
}

output "service_account_email" {
  description = "Dedicated Cloud Run service account with BigQuery MCP + Vertex AI roles"
  value       = google_service_account.app_sa.email
}

output "artifact_registry_url" {
  description = "Artifact Registry Docker repository base URL"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.repo.repository_id}"
}

output "cache_table_id" {
  description = "Persistent BigQuery L2/L3 cache table ID"
  value       = "${var.project_id}.${var.dataset_id}.${google_bigquery_table.agent_query_cache.table_id}"
}
