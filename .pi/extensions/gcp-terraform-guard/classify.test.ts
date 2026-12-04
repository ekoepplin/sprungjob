// Run: node --test .pi/extensions/gcp-terraform-guard/classify.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { classify } from "./classify.ts";

const blocked = [
  "gcloud storage buckets create gs://x --location=europe-west3",
  "gcloud storage rm -r gs://sprungjob-prod/tmp",
  "gcloud storage cp ./a.parquet gs://sprungjob-prod/a.parquet",
  "gcloud projects add-iam-policy-binding dbt-bigquery-core --member=user:x --role=roles/owner",
  "gcloud iam service-accounts create foo",
  "gcloud services enable run.googleapis.com --project=dbt-bigquery-core",
  "gcloud functions deploy billing-killswitch --gen2",
  "gcloud functions call billing-killswitch --data='{}'",
  "gcloud pubsub topics publish billing-budget-alerts --message='{}'",
  "gcloud billing projects unlink dbt-bigquery-core",
  "gcloud run services set-iam-policy svc policy.json",
  "/opt/homebrew/bin/gcloud iam roles update billingKillswitch --project=p",
  "gsutil mb -l EU gs://x",
  "gsutil cp file gs://x/",
  "gsutil iam ch serviceAccount:a:roles/storage.objectAdmin gs://x",
  "gsutil rm gs://x/y",
  "bq mk --dataset --location=EU p:ds",
  "bq rm -r -f -d p:ds",
  "bq load --source_format=PARQUET p:ds.t gs://x/*.parquet",
  "bq query --nouse_legacy_sql 'CREATE TABLE ds.t AS SELECT 1'",
  "bq query --nouse_legacy_sql \"GRANT `roles/bigquery.dataEditor` ON SCHEMA p.ds TO 'serviceAccount:x'\"",
  "bq query --nouse_legacy_sql 'DELETE FROM ds.t WHERE true'",
  "cd infra && terraform apply -auto-approve",
  "terraform destroy",
  "terraform import google_storage_bucket.x p/x",
  "terraform state rm google_storage_bucket.x",
  "echo ok; gcloud storage buckets delete gs://x",
  "FOO=1 gcloud storage buckets update gs://x --versioning",
];

const allowed = [
  "gcloud storage buckets list --project=dbt-bigquery-core",
  "gcloud storage buckets describe gs://sprungjob-prod",
  "gcloud storage ls -r gs://dbt-bigquery-core-tfstate/",
  "gcloud storage cp gs://bucket/function-source.zip ./fnsrc/",
  "gcloud projects get-iam-policy dbt-bigquery-core --format=json",
  "gcloud iam service-accounts list",
  "gcloud functions describe billing-killswitch --region=europe-west3",
  "gcloud logging read 'resource.type=\"cloud_run_revision\"' --limit=10",
  "gcloud config set project dbt-bigquery-core",
  "gcloud config get-value account",
  "gcloud auth application-default print-access-token",
  "gsutil ls gs://x",
  "gsutil cp gs://x/y ./y",
  "gsutil iam get gs://x",
  "bq ls --project_id=dbt-bigquery-core",
  "bq show --format=json p:ds",
  "bq query --nouse_legacy_sql 'SELECT table_id FROM `p.ds.__TABLES__`'",
  "bq query --dry_run --nouse_legacy_sql 'CREATE TABLE ds.t AS SELECT 1'",
  "cd infra && terraform init && terraform plan -out=x.tfplan",
  "terraform validate && terraform fmt -check",
  "terraform state list",
  "terraform show -json",
  "git commit -m 'gcloud create bucket notes'",
  "grep -rn 'bq mk' docs/",
  "ls -la",
];

for (const cmd of blocked) {
  test(`blocks: ${cmd}`, () => assert.notEqual(classify(cmd), null));
}
for (const cmd of allowed) {
  test(`allows: ${cmd}`, () => assert.equal(classify(cmd), null));
}
