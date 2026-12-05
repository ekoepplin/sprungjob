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
| `dlt.tf` | Bucket `dlt-information-retrieval-prod`, dataset `ingest_newsapi_v1`, SA `dlt-ir-pipeline` + grants |
| `billing.tf` | Budget 10 EUR/month → topic `billing-budget-alerts` → function `billing-killswitch` (unlinks billing at 100 %), its SAs + custom role |
| `gitops.tf` | SAs `terraform-plan`, `terraform-apply`, `agent-reader`, PR provider `github-sprungjob-pr` |
| `report/` | Daily report (`.github/workflows/gcp-report.yml`): drift + unmanaged resources/IAM → one issue labelled `gcp-report`. Deliberate exceptions go in `report/allowlist.toml`, each with a reason |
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
