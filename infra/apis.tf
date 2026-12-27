# APIs the managed resources need. Other enabled APIs in the project stay
# unmanaged; disable_on_destroy = false so removing a line never turns an API off.
# (The import block that adopted the original seven is gone: they're in the state,
# and new entries are enabled, not imported.)
locals {
  apis = [
    "bigquery.googleapis.com",
    "cloudasset.googleapis.com", # daily report of unmanaged resources (#6)
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "logging.googleapis.com",       # kill switch heartbeat metric (monitoring.tf)
    "monitoring.googleapis.com",    # billing guard alerts (monitoring.tf)
    "searchconsole.googleapis.com", # read-only Search Console data for agent-reader (#191)
    "serviceusage.googleapis.com",
    "storage.googleapis.com",
    "sts.googleapis.com",
  ]
}

resource "google_project_service" "this" {
  for_each = toset(local.apis)

  service            = each.value
  disable_on_destroy = false
}
