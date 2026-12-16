#!/usr/bin/env bash
# Tests `datacontract dbt test` against the fixture build (#90): the clean fixture passes the
# jobs_current contract, and a deliberately broken fixture value (a duplicated job_id row) fails
# it. Needs docker and uv. Leaves a broken fixture DB behind: rerun `make fixture-build` in
# transformations/ to restore it. Run from the repo root:
#   bash contracts/tests/test_jobs_current_dbt.sh
set -uo pipefail

status=0

docker build -q -t sprungjob-dbt transformations/ >/dev/null || { echo "FAIL: docker build"; exit 1; }
make -C transformations fixture-build >/dev/null 2>&1 || { echo "FAIL: fixture-build"; exit 1; }

# Case 1: clean fixture passes the contract.
if make -C transformations fixture-contract-test >/dev/null 2>&1; then
  echo "PASS: clean fixture passes the contract"
else
  echo "FAIL: clean fixture passes the contract"
  status=1
fi

# Case 2: duplicate a jobs_current row (violates the job_id uniqueness rule) and expect failure.
# The DB file belongs to root (the container wrote it), so edit a copy and replace the original.
uv run --no-project --with duckdb==2.0.1 python - <<'PY' || { echo "FAIL: breaking the fixture"; exit 1; }
import os
import shutil

import duckdb

original = "transformations/.local/fixture.duckdb"
broken = "transformations/.local/fixture.broken.duckdb"
shutil.copyfile(original, broken)
con = duckdb.connect(broken)
con.execute("insert into main.jobs_current select * from main.jobs_current limit 1")
con.close()
os.replace(broken, original)
PY

if make -C transformations fixture-contract-test >/dev/null 2>&1; then
  echo "FAIL: duplicate job_id fails the contract"
  status=1
else
  echo "PASS: duplicate job_id fails the contract"
fi

exit "$status"
