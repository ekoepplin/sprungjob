# Cost guards for the whole project (it is the billing account's only project):
# budget 10 EUR/month → Pub/Sub → Cloud Function billing-killswitch, which unlinks
# billing at 100 %. Careful: a wrong change here can disable billing for the whole
# project or silently remove the safety net.

locals {
  billing_account = "01A84D-E2B434-CFEF40"

  billing_apis = [
    "artifactregistry.googleapis.com",
    "billingbudgets.googleapis.com",
    "cloudbilling.googleapis.com",
    "cloudbuild.googleapis.com",
    "cloudfunctions.googleapis.com",
    "eventarc.googleapis.com",
    "pubsub.googleapis.com",
    "run.googleapis.com",
  ]
}

resource "google_project_service" "billing" {
  for_each = toset(local.billing_apis)

  service            = each.value
  disable_on_destroy = false
}

import {
  for_each = toset(local.billing_apis)
  to       = google_project_service.billing[each.value]
  id       = "${local.project_id}/${each.value}"
}

resource "google_pubsub_topic" "budget_alerts" {
  name = "billing-budget-alerts"
}

import {
  to = google_pubsub_topic.budget_alerts
  id = "projects/${local.project_id}/topics/billing-budget-alerts"
}

# Mails at 50/60/70/100 % of actual spend and at 100 % of the forecast (early warning,
# days before the kill switch) go to the billing admins (default IAM recipients).
# Thresholds only drive mails: every notification goes to the topic regardless.
resource "google_billing_budget" "monthly" {
  billing_account = local.billing_account
  display_name    = local.project_id

  amount {
    specified_amount {
      currency_code = "EUR"
      units         = "10"
    }
  }

  budget_filter {
    calendar_period        = "MONTH"
    credit_types_treatment = "INCLUDE_ALL_CREDITS"
  }

  dynamic "threshold_rules" {
    for_each = [0.5, 0.6, 0.7, 1.0]
    content {
      threshold_percent = threshold_rules.value
      spend_basis       = "CURRENT_SPEND"
    }
  }

  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "FORECASTED_SPEND"
  }

  all_updates_rule {
    pubsub_topic   = google_pubsub_topic.budget_alerts.id
    schema_version = "1.0"
  }
}

import {
  to = google_billing_budget.monthly
  id = "billingAccounts/${local.billing_account}/budgets/e2a6bdf7-6d43-4953-89e9-952f4883410c"
}

# Runtime + trigger identity: may only read the project and unlink its billing.
resource "google_service_account" "killswitch" {
  account_id   = "billing-killswitch"
  display_name = "Billing kill switch (unlinks billing over budget)"
}

import {
  to = google_service_account.killswitch
  id = "projects/${local.project_id}/serviceAccounts/billing-killswitch@${local.project_id}.iam.gserviceaccount.com"
}

resource "google_project_iam_custom_role" "killswitch" {
  role_id     = "billingKillswitch"
  title       = "Billing kill switch"
  description = "Read project billing info and unlink billing"
  permissions = [
    "resourcemanager.projects.deleteBillingAssignment",
    "resourcemanager.projects.get",
  ]
}

import {
  to = google_project_iam_custom_role.killswitch
  id = "projects/${local.project_id}/roles/billingKillswitch"
}

resource "google_project_iam_member" "killswitch" {
  project = local.project_id
  role    = google_project_iam_custom_role.killswitch.id
  member  = "serviceAccount:${google_service_account.killswitch.email}"
}

import {
  to = google_project_iam_member.killswitch
  id = "${local.project_id} projects/${local.project_id}/roles/billingKillswitch serviceAccount:billing-killswitch@${local.project_id}.iam.gserviceaccount.com"
}

# Build identity for the function (instead of the default compute SA).
resource "google_service_account" "function_builder" {
  account_id   = "function-builder"
  display_name = "Cloud Build SA for Cloud Run functions"
}

import {
  to = google_service_account.function_builder
  id = "projects/${local.project_id}/serviceAccounts/function-builder@${local.project_id}.iam.gserviceaccount.com"
}

locals {
  function_builder_roles = [
    "roles/artifactregistry.writer",
    "roles/logging.logWriter",
    "roles/storage.objectViewer",
  ]
}

resource "google_project_iam_member" "function_builder" {
  for_each = toset(local.function_builder_roles)

  project = local.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.function_builder.email}"
}

import {
  for_each = toset(local.function_builder_roles)
  to       = google_project_iam_member.function_builder[each.value]
  id       = "${local.project_id} ${each.value} serviceAccount:function-builder@${local.project_id}.iam.gserviceaccount.com"
}

# Function source = billing-killswitch/ as committed. `source { content }` makes the zip
# byte-stable (no mtimes/modes), so the object name only changes with the code, and a
# code change redeploys the function through the normal PR → plan → gcp-prod apply.
data "archive_file" "killswitch" {
  type        = "zip"
  output_path = "${path.module}/.build/billing-killswitch.zip"

  source {
    content  = file("${path.module}/billing-killswitch/main.py")
    filename = "main.py"
  }
  source {
    content  = file("${path.module}/billing-killswitch/requirements.txt")
    filename = "requirements.txt"
  }
}

resource "google_storage_bucket_object" "killswitch_source" {
  bucket = "gcf-v2-sources-${local.project_number}-europe-west3"
  name   = "billing-killswitch/source-${data.archive_file.killswitch.output_md5}.zip"
  source = data.archive_file.killswitch.output_path

  lifecycle {
    create_before_destroy = true # never leave the function without its source object
  }
}

resource "google_cloudfunctions2_function" "killswitch" {
  name     = "billing-killswitch"
  location = local.region

  build_config {
    runtime         = "python312"
    entry_point     = "handle"
    service_account = google_service_account.function_builder.id

    # Deployed from billing-killswitch/ (see archive_file above). A code change
    # redeploys the live kill switch: owner reviews the diff before approving apply.
    source {
      storage_source {
        bucket     = google_storage_bucket_object.killswitch_source.bucket
        object     = google_storage_bucket_object.killswitch_source.name
        generation = google_storage_bucket_object.killswitch_source.generation
      }
    }
  }

  service_config {
    available_memory                 = "256Mi"
    available_cpu                    = "0.1666"
    timeout_seconds                  = 60
    max_instance_count               = 1
    max_instance_request_concurrency = 1
    service_account_email            = google_service_account.killswitch.email
    ingress_settings                 = "ALLOW_ALL"
    all_traffic_on_latest_revision   = true

    environment_variables = {
      DRY_RUN           = "false" # armed since 2026-12-02 (owner: kill at 10 EUR)
      LOG_EXECUTION_ID  = "true"
      TARGET_PROJECT_ID = local.project_id
    }
  }

  event_trigger {
    trigger_region        = local.region
    event_type            = "google.cloud.pubsub.topic.v1.messagePublished"
    pubsub_topic          = google_pubsub_topic.budget_alerts.id
    retry_policy          = "RETRY_POLICY_DO_NOT_RETRY"
    service_account_email = google_service_account.killswitch.email
  }
}

import {
  to = google_cloudfunctions2_function.killswitch
  id = "projects/${local.project_id}/locations/${local.region}/functions/billing-killswitch"
}

# The Eventarc trigger calls the function's Cloud Run service as the kill switch SA.
resource "google_cloud_run_v2_service_iam_member" "killswitch_invoker" {
  name     = "billing-killswitch"
  location = local.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.killswitch.email}"
}

import {
  to = google_cloud_run_v2_service_iam_member.killswitch_invoker
  id = "projects/${local.project_id}/locations/${local.region}/services/billing-killswitch roles/run.invoker serviceAccount:billing-killswitch@${local.project_id}.iam.gserviceaccount.com"
}

# BigQuery cost brake: at most 50 GiB (51200 MiB) of query bytes per day for the
# whole project. Complements maximum_bytes_billed in the dbt profile.
resource "google_cloud_quotas_quota_preference" "bq_query_per_day" {
  parent   = "projects/${local.project_id}"
  name     = "bq-query-usage-per-day-cap"
  service  = "bigquery.googleapis.com"
  quota_id = "QueryUsagePerDay"

  quota_config {
    preferred_value = "51200"
  }

  lifecycle {
    ignore_changes = [ignore_safety_checks] # request-only field, the API never returns it
  }
}

import {
  to = google_cloud_quotas_quota_preference.bq_query_per_day
  id = "projects/${local.project_id}/locations/global/quotaPreferences/bq-query-usage-per-day-cap"
}
