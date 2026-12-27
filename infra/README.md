# infra/: GCP infrastructure of `dbt-bigquery-core`

Terraform for the whole GCP project. It covers sprungjob, the dlt pipelines of
`ekoepplin/dlt-information-retrieval-utils`, and the shared Workload Identity Federation.
Change GCP here, not by hand. If you had to change something by hand, add an `import` block.

| File | Contents |
|---|---|
| `versions.tf` | Terraform/provider versions, project, region |
| `backend.tf` | State in `gs://dbt-bigquery-core-tfstate` (versioned) |
| `state.tf` | The state bucket itself |
| `apis.tf` | APIs the resources need (never disabled on destroy) |
| `wif.tf` | Pool `github-actions`, providers `github` (dlt) and `github-sprungjob` |
| `sprungjob.tf` | Bucket `sprungjob-prod`, datasets, SA `sprungjob-pipeline` + grants |
| `sprungjob_web.tf` | Private bucket `sprungjob-web` (web export), pool/provider `vercel`, SA `sprungjob-web-reader` (Vercel OIDC, Production only) |
| `dlt.tf` | Bucket `dlt-information-retrieval-prod`, SA `dlt-ir-pipeline` + grants |
| `billing.tf` | Budget 10 EUR/month (mails at 50/60/70/100 % actual, 100 % forecast) → topic `billing-budget-alerts` → function `billing-killswitch` (unlinks billing at 100 %, deployed from `billing-killswitch/`), its SAs + custom role, BigQuery quota 50 GiB/day |
| `monitoring.tf` | Billing guard alerts by mail, see below |
| `gitops.tf` | SAs `terraform-plan`, `terraform-apply`, `agent-reader`, PR provider `github-sprungjob-pr` |
| `report/` | Daily report (`.github/workflows/gcp-report.yml`): drift + unmanaged resources/IAM + billing guard health (`report/collect_billing.sh`) → one issue labelled `gcp-report`. Deliberate exceptions go in `report/allowlist.toml`, each with a reason |
| `billing-killswitch/` | Function code + unit tests (`uv run --no-project --with-requirements requirements.txt --with pytest pytest -q`) |

Kill switch: armed (`DRY_RUN=false`). Changes to `billing.tf` or the function code are reviewed by the owner
before `apply`. A mistake can disable billing for the whole project or silently remove the safety net.

Flow (`.github/workflows/infra.yml`):

1. PR touching `infra/` → CI runs `terraform plan` as `terraform-plan` (read-only) and posts it as a PR comment.
2. Merge to `master` → job `check` plans as `terraform-plan`. Only if there are changes, job `apply` waits for the owner's approval (environment `gcp-prod`) and then applies as `terraform-apply`. Markdown under `infra/` doesn't trigger a run.
3. Locally only `init` / `plan`. Nobody applies from a laptop. In Pi sessions, credentials are read-only (`agent-reader`), so use `terraform plan -lock=false`.

Approving works from the GitHub mobile app too: notification → Review deployments → Approve.

```sh
cd infra
terraform init
terraform plan        # should report "No changes"
```

Rules:
- IAM only through `*_iam_member`, never `*_iam_policy` / `*_iam_binding`. Those are
  authoritative and would remove grants Terraform doesn't know.
- Existing resources are adopted with `import` blocks, never recreated.
- Auth: local ADC (`gcloud auth application-default login`).
- State and `*.tfvars` never go into the repo (it is public).

## Billing guard alerts

Three layers, fastest first:

1. **Kill switch self-test** (every budget notification, ~every 20-30 min): billing API reachable,
   billing enabled, unlink permission, `DRY_RUN=false`. Logs `selftest: ok`, or ERROR with `problems`.
2. **Cloud Monitoring** (`monitoring.tf`, mail to the owner within minutes):

| Alert | Means | Do |
|---|---|---|
| Kill switch silent or failing | No ok self-test for 4 h. Over budget, billing would not be unlinked | Logs of `billing-killswitch`: `problems` field, Eventarc/Pub/Sub delivery, function state. Fix via PR |
| Kill switch error or action | ERROR: self-test failed or crash. ALERT: over budget, billing unlinked (or would be, in DRY_RUN) | Read the log entry. After a kill: find the cost (Billing → Reports), fix it, re-link billing by hand (owner) |
| Changed outside Terraform | Someone but `terraform-apply` touched function, topic, role, or disabled an API | Revert, or adopt in `infra/` via PR |
| BigQuery > 20 GiB billed in 1 h | Runaway queries or several full dbt builds in a row; the quota (`QueryUsagePerDay`) stops them at 50 GiB/day, reset 08:00 UTC | Step summary "Bytes billed" of recent `dbt-bigquery` runs (#198); `INFORMATION_SCHEMA.JOBS` by `total_bytes_billed` needs `bigquery.jobs.listAll` (owner) |

3. **Daily report** (backstop, also when Monitoring or its mail channel fails): function `ACTIVE` and armed,
   last ok self-test < 6 h, no failed self-tests in 24 h, billing enabled, quota granted, spend ≥ 50 %.

The kill switch reacts to billing data, which lags by hours. The 10 EUR are a target, not a hard ceiling;
only the BigQuery quota caps in real time. Unlinking billing can delete resources (Google's warning),
including `gs://sprungjob-prod`.
