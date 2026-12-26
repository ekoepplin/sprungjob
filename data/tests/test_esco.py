"""ESCO pipeline (#184): crawl walk on a fake API, completeness gate, offline load, raw contract."""

import json
from pathlib import Path

import pyarrow.parquet as pq
import yaml

from esco.__main__ import main
from esco.crawl import SCHEME, crawl
from esco.pipeline import filesystem_destination, run_esco

S = "http://data.europa.eu/esco/skill/"


def link(*uris):
    return [{"uri": u, "title": u} for u in uris]


class FakeApi:
    """Skills scheme with two hierarchy levels; S3 hangs below skill S1 (narrowerSkill), S1 is listed twice."""

    def __init__(self, total=3):
        self.total, self.calls = total, []

    def get(self, path, params):
        p = dict(params)
        self.calls.append((path, p))
        assert p["language"] == "de" and p["selectedVersion"] == "v9"
        if path == "resource/taxonomy":
            assert p["uri"] == SCHEME
            return {"_links": {"hasTopConcept": link(S + "C1")}}
        if path == "resource/concept":
            return {
                S + "C1": {"className": "Concept", "title": "Fähigkeiten", "code": "S",
                           "_links": {"narrowerConcept": link(S + "C2"), "narrowerSkill": link(S + "S1")}},
                S + "C2": {"className": "Concept", "title": "Kommunikation", "code": "S1",
                           "_links": {"broaderConcept": {"uri": S + "C1"}, "narrowerSkill": link(S + "S2", S + "S1")}},
            }[p["uri"]]
        if path == "resource/skill":
            uris = [v for k, v in params if k == "uris"]
            return {"_embedded": {u: self.skill(u) for u in uris}}
        if path == "search":
            return {"total": self.total}
        raise AssertionError(path)

    @staticmethod
    def skill(uri):
        links = {"hasSkillType": {"title": "Fähigkeit/Kompetenz"}, "hasReuseLevel": {"title": "sektorübergreifend"},
                 "broaderHierarchyConcept": link(S + "C1")}
        if uri == S + "S1":
            links["narrowerSkill"] = link(S + "S3")
        return {"preferredLabel": {"de": "Label " + uri[-2:]}, "alternativeLabel": {"de": ["alt " + uri[-2:]]},
                "description": {"de": {"literal": "Beschreibung"}}, "status": "released", "_links": links}


def test_crawl_walks_hierarchy_and_narrower_skills():
    result = crawl(FakeApi(), "v9")
    assert set(result.concepts) == {S + "C1", S + "C2"}
    assert set(result.skills) == {S + "S1", S + "S2", S + "S3"}
    assert result.skills[S + "S1"]["alt"] == ["alt S1"]
    assert result.skills[S + "S1"]["type"] == "Fähigkeit/Kompetenz"
    assert result.concepts[S + "C2"]["broader"] == [S + "C1"]
    assert result.complete


def test_run_loads_complete_version(tmp_path):
    info = run_esco(FakeApi(), "v9", filesystem_destination(tmp_path.as_uri()), pipelines_dir=str(tmp_path / "p"))
    assert info["status"] == "complete" and info["skills"] == 3 and info["concepts"] == 2
    skills = pq.read_table(next((tmp_path / "esco_raw" / "skills").rglob("*.parquet"))).to_pylist()
    row = next(r for r in skills if r["uri"] == S + "S1")
    assert row["version"] == "v9" and json.loads(row["alt_labels_de"]) == ["alt S1"]
    assert json.loads(row["hidden_labels_de"]) == []


def test_incomplete_crawl_loads_only_the_run_row(tmp_path):
    rc = main(["--version", "v9", "--bucket-url", tmp_path.as_uri()], api=FakeApi(total=4))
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
    run_esco(FakeApi(), "v9", filesystem_destination(tmp_path.as_uri()), pipelines_dir=str(tmp_path / "p"))
    have = {}
    for table in want:
        schema = pq.read_schema(next((tmp_path / "esco_raw" / table).rglob("*.parquet")))
        have[table] = {f.name: str(f.type).split("[")[0] for f in schema}
    assert have == want
