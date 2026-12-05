# Legacy SA of the former dbt-bigquery-core setup. Its key is gone, and the SA is
# disabled. Managed here only to remove it cleanly (#8): delete this file
# (SA + its project grants) from 2026-12-12 on, once nothing has complained.

resource "google_service_account" "legacy_dbt" {
  account_id   = "dbt-bq-core-service"
  display_name = "dbt-bigquery-core-service-account"
  disabled     = true
}

import {
  to = google_service_account.legacy_dbt
  id = "projects/${local.project_id}/serviceAccounts/dbt-bq-core-service@${local.project_id}.iam.gserviceaccount.com"
}

locals {
  legacy_dbt_roles = ["roles/bigquery.dataEditor", "roles/bigquery.jobUser", "roles/bigquery.readSessionUser"]
}

resource "google_project_iam_member" "legacy_dbt" {
  for_each = toset(local.legacy_dbt_roles)

  project = local.project_id
  role    = each.value
  member  = "serviceAccount:dbt-bq-core-service@${local.project_id}.iam.gserviceaccount.com"
}

import {
  for_each = toset(local.legacy_dbt_roles)
  to       = google_project_iam_member.legacy_dbt[each.value]
  id       = "${local.project_id} ${each.value} serviceAccount:dbt-bq-core-service@${local.project_id}.iam.gserviceaccount.com"
}
