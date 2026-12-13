terraform {
  required_version = ">= 1.11"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.0"
    }
    archive = { # zips billing-killswitch/ for the function source
      source  = "hashicorp/archive"
      version = "~> 2.7"
    }
  }
}

provider "google" {
  project = local.project_id
  region  = local.region

  # User ADC has no quota project of its own; billing budgets API needs one.
  billing_project       = local.project_id
  user_project_override = true
}

locals {
  project_id     = "dbt-bigquery-core"
  project_number = "503049677043"
  region         = "europe-west3" # Frankfurt: sprungjob bucket + datasets (external tables need colocation)
}
