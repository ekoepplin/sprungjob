"""AC2 (#91): the raw-layer data contract matches the dbt sources yml, column for column."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]

TYPE = {"string": "string", "int64": "int64", "bool": "boolean", "timestamp": "timestamp", "date": "date"}


def _want():
    sources = yaml.safe_load((ROOT / "transformations/models/staging/jobsuche/_jobsuche__sources.yml").read_text())
    want = {}
    for table in sources["sources"][0]["tables"]:
        name = "_dlt_loads" if table["name"] == "dlt_loads" else table["name"]
        cols = list(table["columns"]) + list((table.get("external") or {}).get("partitions") or [])
        want[name] = {c["name"]: TYPE[c["data_type"]] for c in cols}
    return want


def _have():
    contract = yaml.safe_load((ROOT / "contracts/jobsuche_raw.odcs.yaml").read_text())
    return {s["name"]: {p["name"]: p.get("physicalType", p["logicalType"]) for p in s["properties"]} for s in contract["schema"]}


def test_raw_contract_matches_sources_yml():
    assert _have() == _want()