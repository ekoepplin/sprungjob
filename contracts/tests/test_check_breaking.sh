#!/usr/bin/env bash
# Tests for contracts/check_breaking.sh (#88). Run from the repo root:
#   bash contracts/tests/test_check_breaking.sh
set -uo pipefail

if [ ! -x contracts/check_breaking.sh ]; then
  echo "FAIL: contracts/check_breaking.sh is missing or not executable"
  exit 1
fi

status=0

# Case 1: removing a column is a breaking change -> non-zero exit.
if ! contracts/check_breaking.sh \
  contracts/fixtures/base.yaml \
  contracts/fixtures/head_removed.yaml >/dev/null 2>&1; then
  echo "PASS: removed column is breaking"
else
  echo "FAIL: removed column is breaking"
  status=1
fi

# Case 2: adding an optional column is not breaking -> zero exit.
if contracts/check_breaking.sh \
  contracts/fixtures/base.yaml \
  contracts/fixtures/head_added.yaml >/dev/null 2>&1; then
  echo "PASS: added optional column is not breaking"
else
  echo "FAIL: added optional column is not breaking"
  status=1
fi

exit "$status"