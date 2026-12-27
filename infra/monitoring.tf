# Proactive checks for the billing guard (billing.tf). Cloud Monitoring mails the owner
# within minutes, instead of waiting for the daily report or for the budget to run out.
#
#   1. heartbeat   no successful kill switch self-test for 4 h (broken trigger, permission,
#                  API, disarmed, or no budget notifications at all)
#   2. events      kill switch logged ERROR or above (failed self-test, crash, kill action)
#   3. tampering   someone other than terraform-apply changed the safety net
#   4. bigquery    more than 20 GiB billed in one hour (daily cap: quota, 50 GiB)
#
# Runbook for every alert: infra/README.md, section "Billing guard alerts".

locals {
  killswitch_logs = <<-EOT
    resource.type="cloud_run_revision"
    resource.labels.service_name="billing-killswitch"
  EOT
  alert_runbook   = "Runbook: https://github.com/ekoepplin/sprungjob/blob/master/infra/README.md#billing-guard-alerts"
}

resource "google_monitoring_notification_channel" "owner_email" {
  display_name = "Owner email (billing guard)"
  type         = "email"
  labels = {
    email_address = trimprefix(local.owner_member, "user:")
  }
}

# The six resources below were built by hand before the report could see them (#75); import
# blocks adopt them. The ids are the numeric names the Cloud APIs use.
import {
  to = google_monitoring_notification_channel.owner_email
  id = "projects/${local.project_id}/notificationChannels/12354890722847511618"
}

# --- 1. heartbeat ------------------------------------------------------------

# One count per budget notification whose self-test passed (billing-killswitch/main.py).
resource "google_logging_metric" "killswitch_selftest_ok" {
  name   = "billing_killswitch/selftest_ok"
  filter = "${local.killswitch_logs}jsonPayload.selftest=\"ok\""

  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
    unit        = "1"
  }
}

import {
  to = google_logging_metric.killswitch_selftest_ok
  id = "projects/${local.project_id}/metrics/billing_killswitch%2Fselftest_ok"
}

import {
  to = google_monitoring_alert_policy.killswitch_heartbeat
  id = "projects/${local.project_id}/alertPolicies/5773323115259406654"
}

resource "google_monitoring_alert_policy" "killswitch_heartbeat" {
  display_name = "Billing guard: kill switch silent or failing (no ok self-test for 4 h)"
  combiner     = "OR"

  conditions {
    display_name = "No ok self-test for 4 h"
    condition_absent {
      filter   = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.killswitch_selftest_ok.name}\" AND resource.type=\"cloud_run_revision\""
      duration = "14400s" # notifications arrive every ~20-30 min; 4 h = no flapping

      # Sum across revisions: a redeploy starts a new series and must not count as absent.
      aggregations {
        alignment_period     = "600s"
        per_series_aligner   = "ALIGN_SUM"
        cross_series_reducer = "REDUCE_SUM"
      }
    }
  }

  notification_channels = [google_monitoring_notification_channel.owner_email.id]

  documentation {
    mime_type = "text/markdown"
    content   = "The billing kill switch has not passed its self-test for 4 hours. Over budget, billing would NOT be unlinked. ${local.alert_runbook}"
  }
}

# --- 2. events ---------------------------------------------------------------

import {
  to = google_monitoring_alert_policy.killswitch_events
  id = "projects/${local.project_id}/alertPolicies/15738804031962273581"
}

resource "google_monitoring_alert_policy" "killswitch_events" {
  display_name = "Billing guard: kill switch error or action"
  combiner     = "OR"

  conditions {
    display_name = "Kill switch logged ERROR or above"
    condition_matched_log {
      filter = "${local.killswitch_logs}severity>=ERROR"
    }
  }

  alert_strategy {
    notification_rate_limit {
      period = "3600s" # at most one mail per hour while it keeps failing
    }
    auto_close = "1800s"
  }

  notification_channels = [google_monitoring_notification_channel.owner_email.id]

  documentation {
    mime_type = "text/markdown"
    content   = "The billing kill switch logged ERROR (failed self-test, crash) or ALERT (over budget: billing unlinked, or would be in DRY_RUN). Check the log entry. ${local.alert_runbook}"
  }
}

# --- 3. tampering ------------------------------------------------------------

# Admin activity on the safety net by anyone but GitOps. Google service agents
# (service-<number>@...) are skipped: they follow up on changes that are caught here anyway.
import {
  to = google_monitoring_alert_policy.billing_guard_tampering
  id = "projects/${local.project_id}/alertPolicies/17897426118026730351"
}

resource "google_monitoring_alert_policy" "billing_guard_tampering" {
  display_name = "Billing guard: changed outside Terraform"
  combiner     = "OR"

  conditions {
    display_name = "Admin activity on kill switch, topic, role or APIs"
    condition_matched_log {
      filter = <<-EOT
        logName="projects/${local.project_id}/logs/cloudaudit.googleapis.com%2Factivity"
        (protoPayload.resourceName:"billing-killswitch" OR protoPayload.resourceName:"billing-budget-alerts" OR protoPayload.resourceName:"roles/billingKillswitch" OR protoPayload.methodName:"DisableService")
        protoPayload.authenticationInfo.principalEmail!="${google_service_account.terraform_apply.email}"
        NOT protoPayload.authenticationInfo.principalEmail=~"^service-[0-9]+@"
      EOT
    }
  }

  alert_strategy {
    notification_rate_limit {
      period = "300s"
    }
    auto_close = "1800s"
  }

  notification_channels = [google_monitoring_notification_channel.owner_email.id]

  documentation {
    mime_type = "text/markdown"
    content   = "Someone changed the billing kill switch, its topic, its role, or disabled an API, outside of infra/ + CI. Revert it or adopt it via PR. ${local.alert_runbook}"
  }
}

# --- 4. bigquery -------------------------------------------------------------

import {
  to = google_monitoring_alert_policy.bigquery_bytes_billed
  id = "projects/${local.project_id}/alertPolicies/4624499365027037975"
}

resource "google_monitoring_alert_policy" "bigquery_bytes_billed" {
  display_name = "Billing guard: BigQuery > 20 GiB billed in 1 h"
  combiner     = "OR"

  conditions {
    display_name = "Bytes billed per hour > 20 GiB"
    condition_threshold {
      filter          = "metric.type=\"bigquery.googleapis.com/query/scanned_bytes_billed\" AND resource.type=\"global\""
      comparison      = "COMPARISON_GT"
      threshold_value = 21474836480 # 20 GiB; the nightly dbt build bills ~9 GiB (27.12.2026, falling with #198); QueryUsagePerDay stops queries at 50 GiB/day
      duration        = "0s"

      aggregations {
        alignment_period     = "3600s"
        per_series_aligner   = "ALIGN_SUM"
        cross_series_reducer = "REDUCE_SUM"
      }
    }
  }

  alert_strategy {
    auto_close = "86400s"
  }

  notification_channels = [google_monitoring_notification_channel.owner_email.id]

  documentation {
    mime_type = "text/markdown"
    content   = "BigQuery billed more than 20 GiB of queries within one hour (normal: one dbt build ~9 GiB, Dec 2026; often several full manual builds in a row). Bytes per node: step summary \"Bytes billed\" of the dbt-bigquery runs (#198). The quota resets at 08:00 UTC. ${local.alert_runbook}"
  }
}
