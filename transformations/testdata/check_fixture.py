"""Acceptance check for the synthetic raw fixture (issue #45). Exit 0 = the fixture is usable.

Run from transformations/:
    uv run --no-project --with duckdb==2.0.1 --with pyyaml python testdata/check_fixture.py [raw_dir]

Checks the fixture against what the models expect, not against how it was made:
- dlt layout: <table>/dt=YYYY-MM-DD/*.parquet for the data tables, _dlt_loads/*.jsonl;
- every column declared in models/staging/jobsuche/_jobsuche__sources.yml exists with a matching type;
- at least two load days, every load completed (_dlt_loads.status = 0), every run complete;
- Jobs that appear on several days, only on the first, only on the last (presence logic needs all three);
- synthetic only: every title comes from tests/fake_api.py ("Testjob <n>").
"""
import sys
from pathlib import Path

import duckdb
import yaml

HERE = Path(__file__).resolve().parent
RAW = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "raw"
SOURCES = HERE.parent / "models/staging/jobsuche/_jobsuche__sources.yml"
DATA_TABLES = ["jobs", "fetches", "runs", "cells", "job_details", "detail_progress"]
TYPES = {  # source yml data_type -> DuckDB types that satisfy it
    "string": {"VARCHAR"},
    "int64": {"BIGINT"},
    "bool": {"BOOLEAN"},
    "timestamp": {"TIMESTAMP WITH TIME ZONE", "TIMESTAMP"},
    "date": {"DATE"},
}

failures: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        failures.append(msg)


def scan(table: str) -> str:
    return (f"read_parquet('{RAW}/{table}/dt=*/*.parquet', hive_partitioning = true, "
            f"union_by_name = true)")


con = duckdb.connect()
declared = {t["name"]: t for t in yaml.safe_load(SOURCES.read_text())["sources"][0]["tables"]}

for table in DATA_TABLES:
    files = sorted((RAW / table).glob("dt=*/*.parquet"))
    check(bool(files), f"{table}: parquet files under {table}/dt=YYYY-MM-DD/")
    if not files:
        continue
    have = {name: typ for name, typ, *_ in con.execute(f"describe select * from {scan(table)}").fetchall()}
    want = {c["name"]: c["data_type"] for c in declared[table].get("columns", [])}
    want.update({p["name"]: p["data_type"] for p in declared[table].get("external", {}).get("partitions", [])})
    for col, typ in want.items():
        check(have.get(col) in TYPES[typ], f"{table}.{col}: declared {typ}, fixture has {have.get(col)}")

loads = sorted((RAW / "_dlt_loads").glob("*.jsonl"))
check(bool(loads), "_dlt_loads: jsonl files present")
if loads:
    statuses = con.execute(f"select distinct status from read_json_auto('{RAW}/_dlt_loads/*.jsonl')").fetchall()
    check(statuses == [(0,)], f"_dlt_loads: every load completed (status = 0), got {statuses}")

if not failures:
    days = con.execute(f"select count(distinct dt) from {scan('jobs')}").fetchone()[0]
    check(days >= 2, f"jobs: at least 2 load days, got {days}")
    bad_runs = con.execute(f"select count(*) from {scan('runs')} where status is distinct from 'complete'").fetchone()[0]
    check(bad_runs == 0, f"runs: every run complete, {bad_runs} are not")
    multi, first_only, last_only = con.execute(f"""
        with d as (select referenznummer, min(dt) lo, max(dt) hi from {scan('jobs')} group by 1),
             b as (select min(dt) first_day, max(dt) last_day from {scan('jobs')})
        select count(*) filter (where lo < hi),
               count(*) filter (where hi = first_day),
               count(*) filter (where lo = last_day)
        from d, b""").fetchone()
    check(multi > 0, f"jobs: some Jobs seen on several days ({multi})")
    check(first_only > 0, f"jobs: some Jobs seen only on the first day ({first_only})")
    check(last_only > 0, f"jobs: some Jobs seen only on the last day ({last_only})")
    real = con.execute(f"""select count(*) from {scan('jobs')}
        where not regexp_matches(json_extract_string(payload, '$.stellenangebotsTitel'), '^Testjob [0-9]+$')
           or json_extract_string(payload, '$.aenderungsdatum') is null""").fetchone()[0]
    check(real == 0, f"jobs: every payload synthetic (fake_api title) with aenderungsdatum, {real} are not")
    # #80: every mapped payload field (vars.payload_fields) is non-null in some rows, so the extraction
    # and its casts run on real-shaped values offline, not only on null.
    fields = yaml.safe_load((HERE.parent / "dbt_project.yml").read_text())["vars"]["payload_fields"]
    for f in fields:
        table = "job_details" if "stg_jobsuche__job_details" in f["models"] else "jobs"
        n = con.execute(f"""select count(*) from {scan(table)}
            where json_extract(payload, '{f["json_path"]}') is not null""").fetchone()[0]
        check(n > 0, f"{table}: payload field {f['json_path']} ({f['column']}) is non-null in some rows ({n})")

print(f"\n{'FAILED' if failures else 'PASSED'}: {len(failures)} failure(s), fixture {RAW}")
sys.exit(1 if failures else 0)
