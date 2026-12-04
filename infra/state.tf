# Bucket for the Terraform state of this stack. Separate from all data buckets:
# pipeline SAs have objectAdmin on those and must not be able to change the state.
resource "google_storage_bucket" "tfstate" {
  name                        = "dbt-bigquery-core-tfstate"
  location                    = "EUROPE-WEST3"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }

  lifecycle {
    prevent_destroy = true
  }
}
