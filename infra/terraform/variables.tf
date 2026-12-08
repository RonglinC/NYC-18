variable "project_id" {
  description = "GCP Project ID hosting a4i_econ.LocalEconomy and Cloud Run"
  type        = string
}

variable "region" {
  description = "GCP region for Artifact Registry, Vertex AI, and Cloud Run"
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery multi-region location for a4i_econ dataset and graph reservation"
  type        = string
  default     = "US"
}

variable "dataset_id" {
  description = "BigQuery dataset name"
  type        = string
  default     = "a4i_econ"
}

variable "graph_name" {
  description = "BigQuery property graph name"
  type        = string
  default     = "LocalEconomy"
}

variable "image_uri" {
  description = "Container image URI built via Cloud Build in Artifact Registry"
  type        = string
  default     = ""
}

variable "default_budget_usd" {
  description = "Default City Council corridor stabilization pool in USD"
  type        = number
  default     = 150000
}

variable "manage_bq_reservation" {
  description = "Set true to create the Enterprise BigQuery Graph reservation via Terraform (false if already created by load.sh)"
  type        = bool
  default     = false
}
