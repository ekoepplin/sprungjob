#!/usr/bin/env bash
# Tests for contracts/check_raw_sync.py (#85): the clean pair passes, a renamed column, a changed
# type and a dropped table each fail. Run from the repo root:
#   bash contracts/tests/test_check_raw_sync.sh
set -uo pipefail

CHECK=contracts/check_raw_sync.py
CONTRACT=contracts/jobsuche_raw.odcs.yaml
SOURCES=transformations/models/staging/jobsuche/_jobsuche__sources.yml

if [ ! -f "$CHECK" ]; then
  echo "FAIL: contracts/check_raw_sync.py is missing"
  exit 1
fi

status=0
work="$(mktemp -d "${TMPDIR:-/tmp}/raw-sync-test.XXXXXX")"
trap 'rm -rf "$work"' EXIT

# The interpreter with PyYAML; CI installs uv, local dev has it too.
PY=(uv run --no-project --with pyyaml python)

run() { "${PY[@]}" "$CHECK" "$1" "$2" >/dev/null 2>&1; }

# Case 1: the committed pair agrees -> exit 0.
if run "$CONTRACT" "$SOURCES"; then
  echo "PASS: clean pair has no drift"
else
  echo "FAIL: clean pair has no drift"
  status=1
fi

# Case 2: a column renamed on one side only -> exit 1.
sed 's/      - name: referenznummer/      - name: referenznummer_renamed/' "$CONTRACT" > "$work/renamed.odcs.yaml"
if ! run "$work/renamed.odcs.yaml" "$SOURCES"; then
  echo "PASS: renamed column is drift"
else
  echo "FAIL: renamed column is drift"
  status=1
fi

# Case 3: a type changed on one side only -> exit 1.
python3 - "$SOURCES" "$work/retyped.yml" <<'PYEOF'
import sys
text = open(sys.argv[1]).read()
broken = text.replace("          - name: page\n            data_type: int64",
                      "          - name: page\n            data_type: string", 1)
assert broken != text, "tamper did not apply"
open(sys.argv[2], "w").write(broken)
PYEOF
if ! run "$CONTRACT" "$work/retyped.yml"; then
  echo "PASS: changed type is drift"
else
  echo "FAIL: changed type is drift"
  status=1
fi

# Case 4: a table missing from the dbt sources -> exit 1.
python3 - "$SOURCES" "$work/no-table.yml" <<'PYEOF'
import sys
text = open(sys.argv[1]).read()
broken = text.replace("      - name: runs\n", "      - name: runs_renamed\n", 1)
assert broken != text, "tamper did not apply"
open(sys.argv[2], "w").write(broken)
PYEOF
if ! run "$CONTRACT" "$work/no-table.yml"; then
  echo "PASS: renamed table is drift"
else
  echo "FAIL: renamed table is drift"
  status=1
fi

exit "$status"