# Optional declarative Enterprise BigQuery Graph reservation (0 baseline, autoscale 50).
# Set -var="manage_bq_reservation=true" on a brand-new GCP project that hasn't run scripts/load.sh.
resource "google_bigquery_reservation" "graph_res" {
  count         = var.manage_bq_reservation ? 1 : 0
  name          = "a4i-graph"
  project       = var.project_id
  location      = var.bq_location
  edition       = "ENTERPRISE"
  slot_capacity = 0
  autoscale {
    max_slots = 50
  }
  depends_on = [google_project_service.apis]
}

resource "google_bigquery_reservation_assignment" "graph_assign" {
  count       = var.manage_bq_reservation ? 1 : 0
  project     = var.project_id
  location    = var.bq_location
  assignee    = "projects/${var.project_id}"
  job_type    = "QUERY"
  reservation = google_bigquery_reservation.graph_res[0].id
}

# Persistent L2/L3 Cache Table for GQL cascades, agent-authored queries, and Grant Memos.
resource "google_bigquery_table" "agent_query_cache" {
  project             = var.project_id
  dataset_id          = var.dataset_id
  table_id            = "agent_query_cache"
  deletion_protection = false
  description         = "Persistent L2/L3 cache for NYC-18 Track 3 BigQuery GQL cascades and Grant Memos."

  schema = jsonencode([
    { name = "cache_key", type = "STRING", mode = "REQUIRED" },
    { name = "tier", type = "STRING", mode = "REQUIRED" },
    { name = "payload_json", type = "STRING", mode = "REQUIRED" },
    { name = "created_at", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "expires_at", type = "TIMESTAMP", mode = "REQUIRED" }
  ])

  depends_on = [google_project_service.apis]
}
