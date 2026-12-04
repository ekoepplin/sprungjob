# dlt pipelines of ekoepplin/dlt-information-retrieval-utils (NewsAPI, Google Trends).
# The pipeline code stays in that repo; only the GCP resources are managed here.

resource "google_storage_bucket" "dlt" {
  name     = "dlt-information-retrieval-prod"
  location = "EU"

  # Created before uniform access became the default; it still uses ACLs.
  uniform_bucket_level_access = false
  public_access_prevention    = "inherited"

  soft_delete_policy {
    retention_duration_seconds = 604800
  }
}

import {
  to = google_storage_bucket.dlt
  id = "${local.project_id}/dlt-information-retrieval-prod"
}

resource "google_bigquery_dataset" "ingest_newsapi_v1" {
  dataset_id = "ingest_newsapi_v1"
  location   = "EU"
}

import {
  to = google_bigquery_dataset.ingest_newsapi_v1
  id = "projects/${local.project_id}/datasets/ingest_newsapi_v1"
}

resource "google_service_account" "dlt_pipeline" {
  account_id   = "dlt-ir-pipeline"
  display_name = "dlt IR Pipelines"
}

import {
  to = google_service_account.dlt_pipeline
  id = "projects/${local.project_id}/serviceAccounts/dlt-ir-pipeline@${local.project_id}.iam.gserviceaccount.com"
}

resource "google_storage_bucket_iam_member" "dlt_pipeline_object_admin" {
  bucket = google_storage_bucket.dlt.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.dlt_pipeline.email}"
}

import {
  to = google_storage_bucket_iam_member.dlt_pipeline_object_admin
  id = "b/dlt-information-retrieval-prod roles/storage.objectAdmin serviceAccount:dlt-ir-pipeline@${local.project_id}.iam.gserviceaccount.com"
}

resource "google_service_account_iam_member" "dlt_pipeline_wif" {
  service_account_id = google_service_account.dlt_pipeline.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "${local.wif_repo_principal}/ekoepplin/dlt-information-retrieval-utils"
}

import {
  to = google_service_account_iam_member.dlt_pipeline_wif
  id = "projects/${local.project_id}/serviceAccounts/dlt-ir-pipeline@${local.project_id}.iam.gserviceaccount.com roles/iam.workloadIdentityUser ${local.wif_repo_principal}/ekoepplin/dlt-information-retrieval-utils"
}
