#!/usr/bin/env bash
# Checks that .github/workflows/datacontract.yml runs on PRs that touch the contracts or the
# dbt YAML that `datacontract dbt sync` writes (#112). Static read, no network. Run from the repo root:
#   bash contracts/tests/test_datacontract_triggers.sh
set -uo pipefail

wf=.github/workflows/datacontract.yml
status=0

for p in \
  "contracts/**" \
  "transformations/models/**" \
  "transformations/tests/datacontract_cli/**" \
  ".github/workflows/datacontract.yml"; do
  if grep -qxF "      - \"$p\"" "$wf"; then
    echo "PASS: pull_request paths include $p"
  else
    echo "FAIL: pull_request paths include $p"
    status=1
  fi
done

exit "$status"
