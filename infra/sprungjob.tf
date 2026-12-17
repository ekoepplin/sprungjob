# Sprungjob Jobsuche pipeline: raw parquet in its own bucket, BigQuery external
# tables + dbt models in europe-west3. See ADR 0003.

resource "google_storage_bucket" "sprungjob" {
  name                        = "sprungjob-prod"
  location                    = "EUROPE-WEST3"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced" # the repo is public; nothing in here ever is

  soft_delete_policy {
    retention_duration_seconds = 604800
  }
}

import {
  to = google_storage_bucket.sprungjob
  id = "${local.project_id}/sprungjob-prod"
}

locals {
  # raw = external tables (dbt sources), sprungjob = prod models, dev = local dbt runs
  sprungjob_datasets = ["sprungjob_raw", "sprungjob", "dev_ekoepplin_sprungjob"]
}

resource "google_bigquery_dataset" "sprungjob" {
  for_each = toset(local.sprungjob_datasets)

  dataset_id = each.value
  location   = local.region
}

import {
  for_each = toset(local.sprungjob_datasets)
  to       = google_bigquery_dataset.sprungjob[each.value]
  id       = "projects/${local.project_id}/datasets/${each.value}"
}

resource "google_service_account" "sprungjob_pipeline" {
  account_id   = "sprungjob-pipeline"
  display_name = "Sprungjob data pipeline (GitHub Actions via WIF)"
}

import {
  to = google_service_account.sprungjob_pipeline
  id = "projects/${local.project_id}/serviceAccounts/sprungjob-pipeline@${local.project_id}.iam.gserviceaccount.com"
}

locals {
  sprungjob_pipeline_member = "serviceAccount:${google_service_account.sprungjob_pipeline.email}"
}

# dlt writes data and its pipeline state.
resource "google_storage_bucket_iam_member" "sprungjob_pipeline_object_admin" {
  bucket = google_storage_bucket.sprungjob.name
  role   = "roles/storage.objectAdmin"
  member = local.sprungjob_pipeline_member
}

import {
  to = google_storage_bucket_iam_member.sprungjob_pipeline_object_admin
  id = "b/sprungjob-prod roles/storage.objectAdmin serviceAccount:sprungjob-pipeline@${local.project_id}.iam.gserviceaccount.com"
}

# gcsfs (dlt's GCS client) checks that the bucket exists before writing, which
# needs storage.buckets.get; objectAdmin lacks it ("Bucket does not exist").
# legacyBucketReader = storage.buckets.get + storage.objects.list, this bucket only.
resource "google_storage_bucket_iam_member" "sprungjob_pipeline_bucket_reader" {
  bucket = google_storage_bucket.sprungjob.name
  role   = "roles/storage.legacyBucketReader"
  member = local.sprungjob_pipeline_member
}

# dbt in CI: run BigQuery jobs ...
resource "google_project_iam_member" "sprungjob_pipeline_job_user" {
  project = local.project_id
  role    = "roles/bigquery.jobUser"
  member  = local.sprungjob_pipeline_member
}

import {
  to = google_project_iam_member.sprungjob_pipeline_job_user
  id = "${local.project_id} roles/bigquery.jobUser serviceAccount:sprungjob-pipeline@${local.project_id}.iam.gserviceaccount.com"
}

# dbt 2 lists the project's datasets (INFORMATION_SCHEMA.SCHEMATA, project level) before it
# creates anything, which needs bigquery.datasets.get on the project; the dataset grants below
# don't cover it (#42, run 49986710393: 403). metadataViewer = dataset/table metadata only, no data.
resource "google_project_iam_member" "sprungjob_pipeline_metadata_viewer" {
  project = local.project_id
  role    = "roles/bigquery.metadataViewer"
  member  = local.sprungjob_pipeline_member
}

# dbt v2 reads query results through the BigQuery Storage Read API (run 49990392157:
# "dbt v2 requires the BigQuery Read Session User role"). Completes dbt's documented
# v2 permission list together with jobUser, metadataViewer and the dataset grants below.
resource "google_project_iam_member" "sprungjob_pipeline_read_session_user" {
  project = local.project_id
  role    = "roles/bigquery.readSessionUser"
  member  = local.sprungjob_pipeline_member
}

# ... and edit only the prod datasets (not dev).
locals {
  sprungjob_pipeline_editable = ["sprungjob_raw", "sprungjob"]
}

resource "google_bigquery_dataset_iam_member" "sprungjob_pipeline_data_editor" {
  for_each = toset(local.sprungjob_pipeline_editable)

  dataset_id = google_bigquery_dataset.sprungjob[each.value].dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = local.sprungjob_pipeline_member
}

import {
  for_each = toset(local.sprungjob_pipeline_editable)
  to       = google_bigquery_dataset_iam_member.sprungjob_pipeline_data_editor[each.value]
  id       = "projects/${local.project_id}/datasets/${each.value} roles/bigquery.dataEditor serviceAccount:sprungjob-pipeline@${local.project_id}.iam.gserviceaccount.com"
}

resource "google_service_account_iam_member" "sprungjob_pipeline_wif" {
  service_account_id = google_service_account.sprungjob_pipeline.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "${local.wif_repo_principal}/ekoepplin/sprungjob"
}

import {
  to = google_service_account_iam_member.sprungjob_pipeline_wif
  id = "projects/${local.project_id}/serviceAccounts/sprungjob-pipeline@${local.project_id}.iam.gserviceaccount.com roles/iam.workloadIdentityUser ${local.wif_repo_principal}/ekoepplin/sprungjob"
}
