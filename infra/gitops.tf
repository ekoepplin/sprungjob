# GitOps: only CI changes GCP. PRs get a read-only plan, master gets apply
# behind the GitHub environment gcp-prod (owner approval). Agents read only.
#
#   terraform-plan   PR + master runs       read-only, plan as PR comment / drift report
#   terraform-apply  gcp-prod job on master owner-level, applies infra/
#   agent-reader     local Pi sessions      read-only, impersonated by the owner (#7)

locals {
  owner_member = "user:eug.koepp@gmail.com"

  # Read access shared by plan and agent-reader. serviceUsageConsumer: the
  # provider bills API quota to the project (user_project_override).
  read_roles = [
    "roles/viewer",
    "roles/iam.securityReviewer",
    "roles/cloudasset.viewer",
    "roles/serviceusage.serviceUsageConsumer",
  ]
}

# PR runs: any ref of sprungjob. Maps the repo to attribute.pr_repository, NOT
# attribute.repository: existing bindings on attribute.repository (sprungjob-pipeline)
# must stay reachable from master only.
resource "google_iam_workload_identity_pool_provider" "sprungjob_pr" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-sprungjob-pr"
  display_name                       = "GitHub sprungjob PRs (plan)"

  attribute_condition = "assertion.repository=='ekoepplin/sprungjob'"
  attribute_mapping = {
    "google.subject"          = "assertion.sub"
    "attribute.pr_repository" = "assertion.repository"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

locals {
  wif_pool_principal = "iam.googleapis.com/projects/${local.project_number}/locations/global/workloadIdentityPools/github-actions"
}

# --- terraform-plan ----------------------------------------------------------

resource "google_service_account" "terraform_plan" {
  account_id   = "terraform-plan"
  display_name = "Terraform plan (CI, read-only)"
}

resource "google_project_iam_member" "terraform_plan" {
  for_each = toset(local.read_roles)

  project = local.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.terraform_plan.email}"
}

resource "google_storage_bucket_iam_member" "terraform_plan_state" {
  bucket = google_storage_bucket.tfstate.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.terraform_plan.email}"
}

resource "google_billing_account_iam_member" "terraform_plan" {
  billing_account_id = local.billing_account
  role               = "roles/billing.viewer"
  member             = "serviceAccount:${google_service_account.terraform_plan.email}"
}

resource "google_service_account_iam_member" "terraform_plan_wif" {
  for_each = toset([
    "principalSet://${local.wif_pool_principal}/attribute.pr_repository/ekoepplin/sprungjob", # PRs
    "principalSet://${local.wif_pool_principal}/attribute.repository/ekoepplin/sprungjob",    # master (drift report)
  ])

  service_account_id = google_service_account.terraform_plan.name
  role               = "roles/iam.workloadIdentityUser"
  member             = each.value
}

# --- terraform-apply ---------------------------------------------------------

resource "google_service_account" "terraform_apply" {
  account_id   = "terraform-apply"
  display_name = "Terraform apply (CI, gcp-prod environment on master)"
}

# Owner-level: the stack grants IAM, creates SAs, custom roles and functions.
resource "google_project_iam_member" "terraform_apply_owner" {
  project = local.project_id
  role    = "roles/owner"
  member  = "serviceAccount:${google_service_account.terraform_apply.email}"
}

# The budget lives on the billing account.
resource "google_billing_account_iam_member" "terraform_apply" {
  billing_account_id = local.billing_account
  role               = "roles/billing.costsManager"
  member             = "serviceAccount:${google_service_account.terraform_apply.email}"
}

# Only jobs in the gcp-prod environment (owner approval, master only) via the
# master-only provider github-sprungjob. The repo uses GitHub's immutable OIDC
# subject (owner@id/repo@id), see GET repos/ekoepplin/sprungjob/actions/oidc/customization/sub.
resource "google_service_account_iam_member" "terraform_apply_wif" {
  service_account_id = google_service_account.terraform_apply.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principal://${local.wif_pool_principal}/subject/repo:ekoepplin@18237090/sprungjob@1377581332:environment:gcp-prod"
}

# --- agent-reader ------------------------------------------------------------

resource "google_service_account" "agent_reader" {
  account_id   = "agent-reader"
  display_name = "Agent reader (local Pi sessions, read-only)"
  description  = "Impersonated by the owner's login in sprungjob Pi sessions. Read-only: changes go through infra/ + CI."
}

resource "google_project_iam_member" "agent_reader" {
  for_each = toset(concat(local.read_roles, [
    "roles/bigquery.dataViewer",
    "roles/bigquery.jobUser", # SELECT queries
  ]))

  project = local.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.agent_reader.email}"
}

resource "google_billing_account_iam_member" "agent_reader" {
  billing_account_id = local.billing_account
  role               = "roles/billing.viewer"
  member             = "serviceAccount:${google_service_account.agent_reader.email}"
}

# The owner's login may impersonate agent-reader (the Pi guard sets it up, #7).
resource "google_service_account_iam_member" "agent_reader_owner" {
  service_account_id = google_service_account.agent_reader.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = local.owner_member
}

# agent-reader may mint tokens for itself only. gcloud ignores --scopes for impersonated
# accounts, so its tokens carry cloud-platform but not webmasters.readonly, which the
# Search Console API requires (#191). A self-minted token with that scope gains nothing
# beyond what agent-reader already holds; Search Console access itself is granted in
# Search Console (Restricted user), not in IAM.
resource "google_service_account_iam_member" "agent_reader_self" {
  service_account_id = google_service_account.agent_reader.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_service_account.agent_reader.email}"
}
