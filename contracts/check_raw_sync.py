#!/usr/bin/env python3
"""Drift gate for the raw-layer contract (#85): the columns in contracts/jobsuche_raw.odcs.yaml
and the dbt sources transformations/models/staging/jobsuche/_jobsuche__sources.yml describe the
same parquet/JSON tables, but only jobs_current is synced automatically (check_sync.sh). The raw
pair is maintained by hand, so this compares the two and fails when they disagree.

Run from the repo root: contracts/check_raw_sync.sh   (or: python3 contracts/check_raw_sync.py)
Without arguments it checks every pair in PAIRS (jobsuche_raw, careers_raw).
With two arguments the paths are overridden (used by the tests to feed tampered copies):

    python3 contracts/check_raw_sync.py <contract.odcs.yaml> <sources.yml>

Exits 0 when both files describe the same tables, columns and types; 1 on drift; 2 on a missing
or unreadable file.

Notes on the two vocabularies:
- dbt names the dlt load log `dlt_loads`, the contract `_dlt_loads` (the folder is `_dlt_loads`).
- dbt declares `dt` as a partition, the contract as a column; both are compared.
- Types are compared through the map below, so dbt's `bool` and the contract's `boolean` match.
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts" / "jobsuche_raw.odcs.yaml"
SOURCES = ROOT / "transformations" / "models" / "staging" / "jobsuche" / "_jobsuche__sources.yml"
# Every hand-maintained raw pair checked without arguments (careers: #215).
PAIRS = [
    (CONTRACT, SOURCES),
    (ROOT / "contracts" / "careers_raw.odcs.yaml",
     ROOT / "transformations" / "models" / "staging" / "careers" / "_careers__sources.yml"),
]

# dbt table name -> contract table name.
TABLE_ALIAS = {"dlt_loads": "_dlt_loads"}
CONTRACT_TABLES = {"jobs", "fetches", "runs", "cells", "job_details", "detail_progress", "_dlt_loads"}

# dbt data_type -> {physicalType, logicalType} of the contract column.
TYPE_MAP = {
    "string": ("string", "string"),
    "int64": ("int64", "integer"),
    "bool": ("boolean", "boolean"),
    "timestamp": (None, "timestamp"),
    "date": ("date", "date"),
}


def contract_columns(entry):
    """{column name: (physicalType or None, logicalType)} in file order."""
    return {
        prop["name"]: (prop.get("physicalType"), prop.get("logicalType"))
        for prop in (entry.get("properties") or [])
    }


def sources_columns(table):
    """[(column name, dbt data_type)] in file order, the partition column appended."""
    columns = [(col["name"], col.get("data_type")) for col in (table.get("columns") or [])]
    columns += [
        (part["name"], part.get("data_type"))
        for part in ((table.get("external") or {}).get("partitions") or [])
    ]
    return columns


def main(argv):
    if len(argv) > 2:
        return check(Path(argv[1]), Path(argv[2]))
    return max(check(contract, sources) for contract, sources in PAIRS)


def check(contract_path, sources_path):
    for path in (contract_path, sources_path):
        if not path.is_file():
            print(f"missing: {path}", file=sys.stderr)
            return 2

    contract = {s["name"]: contract_columns(s) for s in yaml.safe_load(contract_path.read_text())["schema"]}
    sources_doc = yaml.safe_load(sources_path.read_text())
    sources = {
        TABLE_ALIAS.get(table["name"], table["name"]): sources_columns(table)
        for src in sources_doc["sources"]
        for table in (src.get("tables") or [])
    }

    drift = []
    for name in sorted(set(contract) | set(sources)):
        if name not in contract:
            drift.append(f"{name}: in the dbt sources, not in the contract")
            continue
        if name not in sources:
            drift.append(f"{name}: in the contract, not in the dbt sources")
            continue

        want = contract[name]
        got = sources[name]
        want_names = [c for c in want]
        got_names = [c for c, _ in got]
        if want_names != got_names:
            missing = [c for c in want_names if c not in got_names]
            extra = [c for c in got_names if c not in want_names]
            if missing or extra:
                drift.append(
                    f"{name}: columns differ"
                    + (f" (only in the contract: {', '.join(missing)})" if missing else "")
                    + (f" (only in the dbt sources: {', '.join(extra)})" if extra else "")
                )
            elif want_names != got_names:
                drift.append(f"{name}: column order differs")

        for col_name, dbt_type in got:
            if col_name not in want:
                continue
            physical, logical = TYPE_MAP.get(dbt_type, (dbt_type, dbt_type))
            c_physical, c_logical = want[col_name]
            if physical is not None and c_physical != physical:
                drift.append(f"{name}.{col_name}: physicalType {c_physical!r}, dbt data_type {dbt_type!r}")
            if c_logical != logical:
                drift.append(f"{name}.{col_name}: logicalType {c_logical!r}, dbt data_type {dbt_type!r}")

    if drift:
        print(f"drift: {contract_path.name} and {sources_path.name} disagree:", file=sys.stderr)
        for line in drift:
            print(f"  {line}", file=sys.stderr)
        print("fix: change both files together; the contract owns quality rules, the dbt sources own staging.", file=sys.stderr)
        return 1

    print(f"no drift: {contract_path.name} matches {sources_path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))