"""Careers pipeline (#159): adapters on recorded real responses, registry validation, offline load + isolation."""

import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from careers.adapters import SchemaDrift, rss_j2w, smartrecruiters, workday
from careers.http import Blocked
from careers.pipeline import filesystem_destination, run_careers
from careers.registry import RegistryError, Source, load_sources

FIXTURES = Path(__file__).parent / "fixtures" / "careers"
SR = json.loads((FIXTURES / "smartrecruiters_sap.json").read_text())
RSS = (FIXTURES / "rss_j2w_adidas.xml").read_bytes()
SR_BASE = "https://api.smartrecruiters.com/v1/companies/SAPITBusinessSysteme/postings"
RSS_URL = "https://careers.adidas-group.com/jobs/feed.xml"
WD = json.loads((FIXTURES / "workday_airbus.json").read_text())
WD_BASE = "https://ag.wd3.myworkdayjobs.com/wday/cxs/ag/Airbus"


class FakeHttp:
    """Serves the recorded responses; `overrides` maps a URL to a (status, body) to simulate failures."""

    def __init__(self, overrides=None):
        self.overrides, self.calls = overrides or {}, []

    def get(self, url, params=None, headers=None):
        self.calls.append((url, dict(params or {})))
        if url in self.overrides:
            status, body = self.overrides[url]
            return status, {}, body
        if url == SR_BASE:
            page = SR["pages"][0] if params["offset"] == 0 else SR["pages"][1]
            return 200, {}, json.dumps(page).encode()
        if url.startswith(SR_BASE + "/"):
            detail = SR["details"].get(url.rsplit("/", 1)[1])
            return (200, {}, json.dumps(detail).encode()) if detail else (404, {}, b"")
        if url == RSS_URL:
            return 200, {}, RSS
        if url.startswith(WD_BASE + "/job/"):
            detail = WD["details"].get(url[len(WD_BASE):])
            return (200, {}, json.dumps(detail).encode()) if detail else (404, {}, b"")
        return 404, {}, b""

    def post_json(self, url, body, referer=None, headers=None):
        self.calls.append((url, dict(body)))
        if url in self.overrides:
            status, raw = self.overrides[url]
            return status, {}, raw
        if url == WD_BASE + "/jobs":
            if not body["appliedFacets"]:
                return 200, {}, json.dumps(WD["facets_answer"]).encode()
            return 200, {}, json.dumps(WD["list_page"] if body["offset"] == 0 else
                                       {"total": 0, "jobPostings": [], "facets": []}).encode()
        return 404, {}, b""


SAP = Source("sap", "SAP", "smartrecruiters", {"company_id": "SAPITBusinessSysteme", "country": "de"})
ADIDAS = Source("adidas", "adidas", "rss_j2w", {"url": RSS_URL})
AIRBUS = Source("airbus", "Airbus", "workday",
                {"host": "ag.wd3.myworkdayjobs.com", "tenant": "ag", "site": "Airbus", "country": "Germany"})
# The fixture records the English Airbus site, whose facet says "Germany"; production sources.yml uses
# "Deutschland" because both German sites label it that way. Same mechanism, different label.


# --- adapters -------------------------------------------------------------------------------------------------

def test_smartrecruiters_pages_and_details():
    http = FakeHttp()
    fetched = smartrecruiters.fetch(http, SAP.params)
    assert fetched.reported_total == 3
    assert [i for i, _ in fetched.postings] == list(SR["details"])
    assert all(p["jobAd"]["sections"]["jobDescription"]["text"] for _, p in fetched.postings)
    list_calls = [p for u, p in http.calls if u == SR_BASE]
    assert [c["offset"] for c in list_calls] == [0, 2] and all(c["country"] == "de" for c in list_calls)


def test_smartrecruiters_skips_posting_closed_before_detail():
    gone = next(iter(SR["details"]))
    fetched = smartrecruiters.fetch(FakeHttp({f"{SR_BASE}/{gone}": (404, b"")}), SAP.params)
    assert len(fetched.postings) == 2 and fetched.reported_total == 3


def test_smartrecruiters_schema_drift():
    first = next(iter(SR["details"]))
    broken = {k: v for k, v in SR["details"][first].items() if k != "releasedDate"}
    with pytest.raises(SchemaDrift, match="releasedDate"):
        smartrecruiters.fetch(FakeHttp({f"{SR_BASE}/{first}": (200, json.dumps(broken).encode())}), SAP.params)


def test_smartrecruiters_blocked():
    with pytest.raises(Blocked):
        smartrecruiters.fetch(FakeHttp({SR_BASE: (429, b"")}), SAP.params)


def test_rss_feed():
    fetched = rss_j2w.fetch(FakeHttp(), ADIDAS.params)
    assert fetched.reported_total == 3 and len(fetched.postings) == 3
    native_id, payload = fetched.postings[0]
    assert native_id == payload["referencenumber"] and payload["country"] == "Germany"
    assert set(rss_j2w.REQUIRED) <= set(payload)


def test_rss_not_a_feed_is_schema_drift():
    with pytest.raises(SchemaDrift):
        rss_j2w.fetch(FakeHttp({RSS_URL: (200, b"<html><body>maintenance</body></html>")}), ADIDAS.params)


def test_workday_resolves_nested_country_facet_and_fetches_details():
    http = FakeHttp()
    fetched = workday.fetch(http, AIRBUS.params)
    assert fetched.reported_total == 3 and len(fetched.postings) == 3
    lists = [b for u, b in http.calls if u == WD_BASE + "/jobs"]
    germany = next(v["id"] for g in WD["facets_answer"]["facets"][0]["values"] if g.get("facetParameter") ==
                   "locationCountry" for v in g["values"] if v["descriptor"] == "Germany")
    assert lists[1]["appliedFacets"] == {"locationCountry": [germany]} and lists[1]["limit"] == 20
    native_id, payload = fetched.postings[0]
    assert native_id == payload["jobPostingInfo"]["id"] and payload["externalPath"].startswith("/job/")


def test_workday_unknown_country_is_schema_drift():
    with pytest.raises(SchemaDrift, match="Atlantis"):
        workday.fetch(FakeHttp(), {**AIRBUS.params, "country": "Atlantis"})


def test_workday_detail_rate_limit_blocks():
    first = next(iter(WD["details"]))
    with pytest.raises(Blocked):
        workday.fetch(FakeHttp({WD_BASE + first: (429, b"")}), AIRBUS.params)


# --- registry -------------------------------------------------------------------------------------------------

def test_registry_in_repo_is_valid():
    ids = [s.id for s in load_sources()]
    assert {"sap", "adidas"} <= set(ids)


@pytest.mark.parametrize("entry, message", [
    ("- {id: Sap, company: SAP, ats: smartrecruiters}", "snake_case"),
    ("- {id: sap, company: SAP, ats: taleo}", "unknown ats"),
    ("- {id: sap, company: SAP, ats: smartrecruiters, url: x}", "unknown keys"),
    ("- {id: sap, ats: smartrecruiters}", "missing keys"),
    ("- {id: sap, company: SAP, ats: rss_j2w}\n- {id: sap, company: SAP, ats: rss_j2w}", "duplicate"),
])
def test_registry_rejects(tmp_path, entry, message):
    path = tmp_path / "sources.yml"
    path.write_text(entry)
    with pytest.raises(RegistryError, match=message):
        load_sources(path)


# --- pipeline -------------------------------------------------------------------------------------------------

def _rows(root: Path, table: str) -> list[dict]:
    files = sorted((root / "careers_raw" / table).rglob("*.parquet"))
    return [row for f in files for row in pq.read_table(f).to_pylist()]


def test_run_loads_snapshot(tmp_path):
    info = run_careers(FakeHttp(), [SAP, ADIDAS], filesystem_destination(tmp_path.as_uri()),
                       pipelines_dir=str(tmp_path / "p"))
    assert info["failed"] == [] and info["postings"] == 6
    postings = _rows(tmp_path, "postings")
    assert {(p["source_id"], p["ats"]) for p in postings} == {("sap", "smartrecruiters"), ("adidas", "rss_j2w")}
    assert all(json.loads(p["payload"]) and len(p["payload_hash"]) == 64 for p in postings)
    source_runs = {r["source_id"]: r for r in _rows(tmp_path, "source_runs")}
    assert source_runs["sap"]["complete"] and source_runs["adidas"]["complete"]
    assert _rows(tmp_path, "runs")[0]["status"] == "complete"
    assert any(p.parent.name.startswith("dt=") for p in (tmp_path / "careers_raw" / "postings").rglob("*.parquet"))


def test_failing_source_does_not_stop_others(tmp_path):
    info = run_careers(FakeHttp({RSS_URL: (403, b"")}), [SAP, ADIDAS], filesystem_destination(tmp_path.as_uri()),
                       pipelines_dir=str(tmp_path / "p"))
    assert info["failed"] == ["adidas"]
    assert {p["source_id"] for p in _rows(tmp_path, "postings")} == {"sap"}
    adidas = {r["source_id"]: r for r in _rows(tmp_path, "source_runs")}["adidas"]
    assert adidas["status"] == "blocked" and not adidas["complete"] and adidas["fetched"] == 0
    assert _rows(tmp_path, "runs")[0]["status"] == "partial"


def test_incomplete_snapshot_is_flagged(tmp_path):
    gone = next(iter(SR["details"]))
    run_careers(FakeHttp({f"{SR_BASE}/{gone}": (404, b"")}), [SAP], filesystem_destination(tmp_path.as_uri()),
                pipelines_dir=str(tmp_path / "p"))
    sap = _rows(tmp_path, "source_runs")[0]
    assert sap["status"] == "ok" and sap["fetched"] == 2 and sap["reported_total"] == 3 and not sap["complete"]


def test_disabled_source_skipped_unless_named(tmp_path):
    off = Source("adidas", "adidas", "rss_j2w", {"url": RSS_URL}, enabled=False)
    info = run_careers(FakeHttp(), [SAP, off], filesystem_destination(tmp_path.as_uri()),
                       pipelines_dir=str(tmp_path / "p"))
    assert info["sources"] == 1
    info = run_careers(FakeHttp(), [SAP, off], filesystem_destination((tmp_path / "b").as_uri()),
                       pipelines_dir=str(tmp_path / "p2"), only={"adidas"})
    assert info["sources"] == 1 and info["postings"] == 3


# --- raw contract ---------------------------------------------------------------------------------------------

ARROW = {"string": "string", "int64": "int64", "boolean": "bool", "timestamp": "timestamp"}


def test_loaded_parquet_matches_raw_contract(tmp_path):
    """contracts/careers_raw.odcs.yaml lists exactly the columns and types the pipeline writes (dt = partition)."""
    import yaml
    contract = yaml.safe_load((Path(__file__).resolve().parents[2] / "contracts/careers_raw.odcs.yaml").read_text())
    want = {s["name"]: {p["name"]: ARROW[p.get("physicalType", p["logicalType"])]
                        for p in s["properties"] if p["name"] != "dt"} for s in contract["schema"]}
    run_careers(FakeHttp(), [SAP, ADIDAS], filesystem_destination(tmp_path.as_uri()), pipelines_dir=str(tmp_path / "p"))
    have = {}
    for table in want:
        schema = pq.read_schema(next((tmp_path / "careers_raw" / table).rglob("*.parquet")))
        have[table] = {f.name: str(f.type).split("[")[0] for f in schema}
    assert have == want
