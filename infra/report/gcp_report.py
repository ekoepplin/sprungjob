"""Daily GCP report: Terraform drift + resources and IAM bindings Terraform doesn't know.

Inputs are files the workflow produces (stdlib only, no installs):
  state.json   terraform show -json
  assets.json  gcloud asset search-all-resources --format=json
  iam.json     gcloud projects get-iam-policy --format=json
  keys.json    user-managed SA keys (gcloud iam service-accounts keys list --managed-by=user),
               used instead of the asset index, which keeps deleted keys for a long time
  plan.txt     terraform plan output, plus --plan-exit (0 no changes, 2 changes)
  billing.json billing guard health (report/collect_billing.sh), optional

Writes the issue body to --out and prints the number of findings.
"""

import argparse
import json
import re
import tomllib
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import unquote

PROJECT = "dbt-bigquery-core"


# Attributes that identify a resource (or a resource it creates, e.g. the Cloud Run
# service and Eventarc trigger of a function). Other strings (descriptions, access
# lists with emails, labels) must not count, or they would hide unmanaged resources.
IDENTITY_KEYS = {"id", "name", "email", "self_link", "service", "trigger"}


def state_strings(state: dict) -> set[str]:
    """Identity values anywhere in the Terraform state, including nested blocks."""
    found: set[str] = set()

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in IDENTITY_KEYS and isinstance(x, str):
                    found.add(x)
                else:
                    walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    def module(m):
        for r in m.get("resources", []):
            walk(r.get("values", {}))
        for child in m.get("child_modules", []):
            module(child)

    module(state.get("values", {}).get("root_module", {}))
    return found


def state_iam(state: dict) -> set[tuple[str, str]]:
    root = state.get("values", {}).get("root_module", {})
    return {
        (r["values"]["role"], r["values"]["member"])
        for r in root.get("resources", [])
        if r["type"] == "google_project_iam_member"
    }


def asset_keys(asset: dict) -> set[str]:
    """Ways the asset could appear in the state."""
    name = asset["name"]
    path = re.sub(r"^//[^/]+/", "", name)
    keys = {name, path, f"{PROJECT}/{path}"}
    # Monitoring/logging assets carry the project number and URL-encoded names ("%2F");
    # the state has the project id and plain names (#108).
    by_id = re.sub(r"^projects/\d+/", f"projects/{PROJECT}/", unquote(path))
    keys.add(by_id)
    if asset["assetType"] == "logging.googleapis.com/LogMetric":
        keys.add(by_id.split("/metrics/", 1)[-1])  # state id = bare metric name
    if asset["assetType"] == "storage.googleapis.com/Bucket":
        keys.add(path)  # bucket id in the state = bare name (path is already the name)
    attrs = asset.get("additionalAttributes") or {}
    if attrs.get("email"):
        keys.add(attrs["email"])
    return keys


def allowed_asset(asset: dict, allow: dict) -> bool:
    if any(t["type"] == asset["assetType"] for t in allow.get("asset_types", [])):
        return True
    return any(re.search(a["pattern"], asset["name"]) for a in allow.get("assets", []))


def allowed_iam(role: str, member: str, allow: dict) -> bool:
    return any(
        re.search(e["member"], member) and re.search(e.get("role", ".*"), role)
        for e in allow.get("iam", [])
    )


def suggestion(asset: dict) -> str:
    t, name = asset["assetType"], asset["name"]
    path = re.sub(r"^//[^/]+/", "", name)
    last = path.rsplit("/", 1)[-1]
    if t == "storage.googleapis.com/Bucket":
        return f'import `google_storage_bucket` id `{PROJECT}/{last}`, or delete'
    if t == "iam.googleapis.com/ServiceAccount":
        return f"import `google_service_account` id `{path}`, or disable → delete"
    if t == "iam.googleapis.com/ServiceAccountKey":
        return "delete the key (CI uses WIF; keys are long-lived secrets)"
    if t == "bigquery.googleapis.com/Dataset":
        return f"import `google_bigquery_dataset` id `{path}`, or delete"
    if t == "cloudquotas.googleapis.com/QuotaPreference":
        return f"import `google_cloud_quotas_quota_preference` id `{path}`"
    return "import into infra/, delete, or allowlist with a reason"


def label(asset: dict) -> str:
    # Key names carry the SA's numeric id; the display name carries its email.
    if asset["assetType"] == KEY_TYPE:
        return asset.get("displayName") or asset["name"]
    return asset["name"]


KEY_TYPE = "iam.googleapis.com/ServiceAccountKey"


def unmanaged_assets(assets, known, allow):
    return [a for a in assets if a["assetType"] != KEY_TYPE
            and not allowed_asset(a, allow) and not (asset_keys(a) & known)]


def key_findings(keys: list[dict]) -> list[dict]:
    """Every user-managed key is a finding: CI uses WIF, keys are long-lived secrets."""
    return [{"assetType": KEY_TYPE, "name": k["name"], "displayName": k["name"]} for k in keys]


def unmanaged_iam(policy, managed, allow):
    out = []
    for b in policy.get("bindings", []):
        for m in b["members"]:
            if (b["role"], m) not in managed and not allowed_iam(b["role"], m, allow):
                out.append((b["role"], m))
    return sorted(out)


# Billing guard (billing.tf, monitoring.tf). Monitoring alerts within minutes; this daily
# check is the backstop, e.g. when Monitoring itself or its mail channel is broken.
HEARTBEAT_MAX_AGE = timedelta(hours=6)
QUOTA_MIB_PER_DAY = "51200"
SPEND_WARN = 0.5


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def billing_findings(b: dict) -> list[str]:
    out = []
    for key in ("function", "billing", "quota"):
        if not b.get(key):
            out.append(f"could not read `{key}` (see the collect step's log)")

    fn = b.get("function") or {}
    if fn:
        if fn.get("state") != "ACTIVE":
            out.append(f"kill switch function state is `{fn.get('state')}`, not `ACTIVE`")
        dry = fn.get("serviceConfig", {}).get("environmentVariables", {}).get("DRY_RUN")
        if dry != "false":
            out.append(f"kill switch not armed: `DRY_RUN={dry}`")

    ok = b.get("selftest_ok") or []
    if not ok:
        out.append("no successful kill switch self-test in the last 24 h")
    else:
        age = ts(b["now"]) - ts(ok[0]["timestamp"])
        if age > HEARTBEAT_MAX_AGE:
            out.append(f"last successful kill switch self-test is {age} old (max {HEARTBEAT_MAX_AGE})")
        p = ok[0].get("jsonPayload", {})
        if p.get("budget") and p.get("cost", 0) >= SPEND_WARN * p["budget"]:
            out.append(f"spend this month {p['cost']} of {p['budget']} EUR "
                       f"({round(100 * p['cost'] / p['budget'])} %); kill switch fires at 100 %")

    for e in b.get("selftest_failed") or []:
        problems = "; ".join(e.get("jsonPayload", {}).get("problems", [])) or "no details"
        out.append(f"kill switch self-test failed at {e['timestamp']}: {problems}")

    if b.get("billing") and b["billing"].get("billingEnabled") is not True:
        out.append("billing is disabled for the project (kill switch fired, or unlinked by hand)")

    q = (b.get("quota") or {}).get("quotaConfig", {})
    if b.get("quota") and q.get("grantedValue") != QUOTA_MIB_PER_DAY:
        out.append(f"BigQuery QueryUsagePerDay quota granted `{q.get('grantedValue')}` MiB, expected {QUOTA_MIB_PER_DAY}")
    return out


def render(plan_exit, plan_text, assets, iam, run_url, billing=()) -> str:
    lines = ["Daily check of `dbt-bigquery-core` against `infra/`.", ""]
    if billing:
        lines += ["## Billing guard", "", *[f"- {f}" for f in billing], "",
                  "Runbook: `infra/README.md`, section \"Billing guard alerts\".", ""]
    if plan_exit == 2:
        lines += ["## Drift: `terraform plan` shows changes", "",
                  "Reality differs from `infra/`. Revert the manual change, or adopt it in `infra/` via PR.", "",
                  "```", plan_text[-30000:].strip(), "```", ""]
    if assets:
        lines += ["## Unmanaged resources", "", "| Type | Resource | Suggestion |", "|---|---|---|"]
        lines += [f"| `{a['assetType']}` | `{label(a)}` | {suggestion(a)} |" for a in assets]
        lines.append("")
    if iam:
        lines += ["## Unmanaged project IAM bindings", "", "| Role | Member | Suggestion |", "|---|---|---|"]
        lines += [f"| `{r}` | `{m}` | `google_project_iam_member`, id `{PROJECT} {r} {m}`, or remove |" for r, m in iam]
        lines.append("")
    lines += ["Every entry: import into `infra/`, delete, or add to `infra/report/allowlist.toml` with a reason.",
              f"Run: {run_url}"]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser()
    for f in ("state", "assets", "iam", "keys", "plan", "allowlist", "out"):
        p.add_argument(f"--{f}", required=True, type=Path)
    p.add_argument("--plan-exit", required=True, type=int)
    p.add_argument("--run-url", default="")
    p.add_argument("--billing", type=Path, help="billing.json from report/collect_billing.sh")
    args = p.parse_args()

    state = json.loads(args.state.read_text())
    allow = tomllib.loads(args.allowlist.read_text())
    assets = unmanaged_assets(json.loads(args.assets.read_text()), state_strings(state), allow)
    assets += key_findings(json.loads(args.keys.read_text()))
    iam = unmanaged_iam(json.loads(args.iam.read_text()), state_iam(state), allow)
    drift = args.plan_exit == 2

    billing = billing_findings(json.loads(args.billing.read_text())) if args.billing else []

    findings = len(assets) + len(iam) + int(drift) + len(billing)
    args.out.write_text(render(args.plan_exit, args.plan.read_text(), assets, iam, args.run_url, billing))
    print(findings)


if __name__ == "__main__":
    main()
