# APIs the managed resources need. Other enabled APIs in the project stay
# unmanaged; disable_on_destroy = false so removing a line never turns an API off.
locals {
  apis = [
    "bigquery.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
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

import {
  for_each = toset(local.apis)
  to       = google_project_service.this[each.value]
  id       = "${local.project_id}/${each.value}"
}
