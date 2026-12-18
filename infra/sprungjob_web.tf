# Web export of the tagged Jobs (#144, ADR 0008): a private bucket the web app on Vercel reads
# through OIDC federation (https://vercel.com/docs/oidc/gcp), no key, nothing public. Separate
# from sprungjob-prod, so the app's identity can never read the raw payloads.

resource "google_storage_bucket" "sprungjob_web" {
  name                        = "sprungjob-web"
  location                    = "EUROPE-WEST3"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced" # one request must never hand out all Jobs (ADR 0001)

  soft_delete_policy {
    retention_duration_seconds = 604800
  }
}

# The pipeline SA writes the export after the daily dbt build (jobsuche.yml, job web-export).
resource "google_storage_bucket_iam_member" "sprungjob_web_pipeline_admin" {
  bucket = google_storage_bucket.sprungjob_web.name
  role   = "roles/storage.objectAdmin"
  member = local.sprungjob_pipeline_member
}

# objectAdmin lacks storage.buckets.get, which the CLI may read before writing.
resource "google_storage_bucket_iam_member" "sprungjob_web_pipeline_reader" {
  bucket = google_storage_bucket.sprungjob_web.name
  role   = "roles/storage.legacyBucketReader"
  member = local.sprungjob_pipeline_member
}

# --- Vercel: the web app reads the export -------------------------------------

locals {
  vercel_team = "ekoepplins-projects"
  # Production of datadidact-homepage only; previews keep the live Jobsuche API.
  vercel_subject = "owner:${local.vercel_team}:project:datadidact-homepage:environment:production"
}

resource "google_iam_workload_identity_pool" "vercel" {
  workload_identity_pool_id = "vercel"
  display_name              = "Vercel"
}

resource "google_iam_workload_identity_pool_provider" "vercel" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.vercel.workload_identity_pool_id
  workload_identity_pool_provider_id = "vercel"
  display_name                       = "Vercel ${local.vercel_team}"

  attribute_condition = "assertion.sub=='${local.vercel_subject}'"
  attribute_mapping = {
    "google.subject" = "assertion.sub"
  }

  oidc {
    issuer_uri = "https://oidc.vercel.com/${local.vercel_team}" # issuer mode "Team"
    # The default aud of a Vercel token: no audience handling in the app code.
    allowed_audiences = ["https://vercel.com/${local.vercel_team}"]
  }
}

resource "google_service_account" "sprungjob_web_reader" {
  account_id   = "sprungjob-web-reader"
  display_name = "Sprungjob web app on Vercel (OIDC), reads the web export"
}

resource "google_service_account_iam_member" "sprungjob_web_reader_vercel" {
  service_account_id = google_service_account.sprungjob_web_reader.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principal://iam.googleapis.com/${google_iam_workload_identity_pool.vercel.name}/subject/${local.vercel_subject}"
}

resource "google_storage_bucket_iam_member" "sprungjob_web_reader" {
  bucket = google_storage_bucket.sprungjob_web.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.sprungjob_web_reader.email}"
}
