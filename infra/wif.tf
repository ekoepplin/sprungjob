# Workload Identity Federation: GitHub Actions authenticate without key files.
# One pool, one provider per repo, each restricted by an attribute condition.

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github-actions"
  display_name              = "GitHub Actions"
}

import {
  to = google_iam_workload_identity_pool.github
  id = "projects/${local.project_id}/locations/global/workloadIdentityPools/github-actions"
}

# dlt-information-retrieval-utils (any ref).
resource "google_iam_workload_identity_pool_provider" "dlt" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"

  attribute_condition = "assertion.repository=='ekoepplin/dlt-information-retrieval-utils'"
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

import {
  to = google_iam_workload_identity_pool_provider.dlt
  id = "projects/${local.project_id}/locations/global/workloadIdentityPools/github-actions/providers/github"
}

# sprungjob, master only: other branches can't reach production data.
resource "google_iam_workload_identity_pool_provider" "sprungjob" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-sprungjob"
  display_name                       = "GitHub sprungjob"

  attribute_condition = "assertion.repository=='ekoepplin/sprungjob' && assertion.ref=='refs/heads/master'"
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

import {
  to = google_iam_workload_identity_pool_provider.sprungjob
  id = "projects/${local.project_id}/locations/global/workloadIdentityPools/github-actions/providers/github-sprungjob"
}

locals {
  wif_repo_principal = "principalSet://iam.googleapis.com/projects/${local.project_number}/locations/global/workloadIdentityPools/github-actions/attribute.repository"
}
