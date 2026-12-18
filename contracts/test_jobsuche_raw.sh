#!/usr/bin/env bash
# Test the raw-layer contract against the synthetic fixture (#91).
# Build the fixture first: cd data && uv run python -m tests.make_raw_fixture
set -euo pipefail
cd "$(dirname "$0")/.."

DC=(uvx --from "datacontract-cli[duckdb]==1.2.12" datacontract)
C=contracts/jobsuche_raw.odcs.yaml

# Each server reads only one format, so always pass --server and --schema-name.
for t in jobs fetches runs cells job_details detail_progress; do
  "${DC[@]}" test --server fixture --schema-name "$t" "$C"
done
"${DC[@]}" test --server fixture_loads --schema-name _dlt_loads "$C"