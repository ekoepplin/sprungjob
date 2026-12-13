#!/usr/bin/env bash
# Billing guard health → billing.json for gcp_report.py --billing. Read-only (viewer roles).
# A failed read becomes null, which the report turns into a finding instead of a silent pass.
# Usage: report/collect_billing.sh > billing.json
set -uo pipefail

P=dbt-bigquery-core
SVC='resource.type="cloud_run_revision" AND resource.labels.service_name="billing-killswitch"'

read_json() { # cmd... → JSON on stdout, or null on any failure
  local out
  if out=$("$@" 2>/dev/null) && [ -n "$out" ] && jq -e . >/dev/null 2>&1 <<<"$out"; then
    echo "$out"
  else
    echo "read failed: $*" >&2
    echo null
  fi
}

token=$(gcloud auth print-access-token 2>/dev/null)

jq -n \
  --arg now "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --argjson function "$(read_json gcloud functions describe billing-killswitch --region=europe-west3 --project=$P --format=json)" \
  --argjson ok "$(read_json gcloud logging read "$SVC AND jsonPayload.selftest=\"ok\"" --project=$P --freshness=1d --limit=1 --format=json)" \
  --argjson failed "$(read_json gcloud logging read "$SVC AND jsonPayload.selftest=\"failed\"" --project=$P --freshness=1d --limit=20 --format=json)" \
  --argjson billing "$(read_json gcloud billing projects describe $P --format=json)" \
  --argjson quota "$(read_json curl -sf -H "Authorization: Bearer $token" -H "x-goog-user-project: $P" \
    "https://cloudquotas.googleapis.com/v1/projects/$P/locations/global/quotaPreferences/bq-query-usage-per-day-cap")" \
  '{now: $now, function: $function, selftest_ok: ($ok // []), selftest_failed: ($failed // []), billing: $billing, quota: $quota}'
