terraform {
  backend "gcs" {
    bucket = "dbt-bigquery-core-tfstate"
    prefix = "infra"
  }
}
