"""ESCO pipeline (#184): crawl walk on a fake API, completeness gate, offline load, raw contract."""

import json
from pathlib import Path

import pyarrow.parquet as pq
import yaml

from esco.__main__ import main
from esco.crawl import crawl
from esco.pipeline import filesystem_destination, run_esco
from tests.fake_esco import S, FakeEscoApi


def test_crawl_walks_hierarchy_and_narrower_skills():
    result = crawl(FakeEscoApi("v9"), "v9")
    assert set(result.concepts) == {S + "C1", S + "C2"}
    assert set(result.skills) == {S + "S1", S + "S2", S + "S3"}
    assert result.skills[S + "S1"]["alt"] == ["Kasse bedienen", "Kassensystem bedienen"]
    assert result.skills[S + "S1"]["type"] == "Fähigkeit/Kompetenz"
    assert result.concepts[S + "C2"]["broader"] == [S + "C1"]
    assert result.complete


def test_run_loads_complete_version(tmp_path):
    info = run_esco(FakeEscoApi("v9"), "v9", filesystem_destination(tmp_path.as_uri()),
                    pipelines_dir=str(tmp_path / "p"))
    assert info["status"] == "complete" and info["skills"] == 3 and info["concepts"] == 2
    skills = pq.read_table(next((tmp_path / "esco_raw" / "skills").rglob("*.parquet"))).to_pylist()
    row = next(r for r in skills if r["uri"] == S + "S1")
    assert row["version"] == "v9" and json.loads(row["hidden_labels_de"]) == ["Kasse"]
    assert json.loads(next(r for r in skills if r["uri"] == S + "S2")["hidden_labels_de"]) == []
    labels = pq.read_table(next((tmp_path / "esco_raw" / "labels").rglob("*.parquet"))).to_pylist()
    assert sorted((r["label_de"], r["label_type"]) for r in labels if r["uri"] == S + "S1") == [
        ("Kasse", "hidden"), ("Kasse bedienen", "alt"), ("Kassensystem bedienen", "alt"),
        ("Registrierkasse bedienen", "preferred")]


def test_incomplete_crawl_loads_only_the_run_row(tmp_path):
    rc = main(["--version", "v9", "--bucket-url", tmp_path.as_uri()], api=FakeEscoApi("v9", total=4))
    assert rc == 1
    assert not (tmp_path / "esco_raw" / "skills").exists()
    runs = pq.read_table(next((tmp_path / "esco_raw" / "runs").rglob("*.parquet"))).to_pylist()
    assert runs[0]["status"] == "incomplete" and runs[0]["reported_total"] == 4


ARROW = {"string": "string", "int64": "int64", "timestamp": "timestamp"}


def test_loaded_parquet_matches_raw_contract(tmp_path):
    """contracts/esco_raw.odcs.yaml lists exactly the columns and types the pipeline writes (dt = partition)."""
    contract = yaml.safe_load((Path(__file__).resolve().parents[2] / "contracts/esco_raw.odcs.yaml").read_text())
    want = {s["name"]: {p["name"]: ARROW[p.get("physicalType", p["logicalType"])]
                        for p in s["properties"] if p["name"] != "dt"} for s in contract["schema"]}
    run_esco(FakeEscoApi("v9"), "v9", filesystem_destination(tmp_path.as_uri()), pipelines_dir=str(tmp_path / "p"))
    have = {}
    for table in want:
        schema = pq.read_schema(next((tmp_path / "esco_raw" / table).rglob("*.parquet")))
        have[table] = {f.name: str(f.type).split("[")[0] for f in schema}
    assert have == want
