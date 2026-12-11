"""A Delta run end to end, only through the seam: `run_delta(FakeJobsucheApi, local filesystem destination)`."""

import datetime as dt
import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from jobsuche.pipeline import DATASET, filesystem_destination, run_delta
from jobsuche.planner import CAP, CellTooLarge, FacetSumMismatch

from .fake_api import FakeJob, FakeJobsucheApi, make_stock


def run(tmp_path: Path, api: FakeJobsucheApi, name: str = "run"):
    bucket = tmp_path / "bucket"
    run_delta(api, filesystem_destination(bucket.as_uri()), pipelines_dir=str(tmp_path / f"pipelines-{name}"))
    return bucket / DATASET


def read(root: Path, table: str) -> list[dict]:
    return [r for f in sorted(root.glob(f"{table}/dt=*/*.parquet")) for r in pq.read_table(f).to_pylist()]


@pytest.fixture(scope="module")
def delta_run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("delta")
    api = FakeJobsucheApi(make_stock(n_delta=25_000))
    return api, run(tmp, api)


def test_writes_the_raw_tables_under_the_utc_date(delta_run):
    _, root = delta_run
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    for table in ("jobs", "fetches", "runs"):
        folders = {p.name for p in (root / table).iterdir()}
        assert folders == {f"dt={today}"}, table
    loads = [json.loads(line) for f in (root / "_dlt_loads").glob("*.jsonl") for line in f.read_text().splitlines()]
    assert [load["status"] for load in loads] == [0]
    load_id = loads[0]["load_id"]
    assert all(f.name.startswith(f"{load_id}.") for f in root.glob("*/dt=*/*.parquet"))  # one load per run


def test_every_delta_job_is_in_jobs_and_no_cell_exceeds_the_cap(delta_run):
    api, root = delta_run
    jobs, fetches = read(root, "jobs"), read(root, "fetches")
    assert {j["referenznummer"] for j in jobs} == api.delta_ids()
    assert len(jobs) == len(api.delta_ids())
    assert len(fetches) > 1 and all(f["reported_count"] <= CAP for f in fetches)
    assert sum(f["reported_count"] for f in fetches) == len(api.delta_ids())  # facet sums match
    assert all(f["complete"] and f["kind"] == "delta" for f in fetches)
    assert {j["fetch_id"] for j in jobs} == {f["fetch_id"] for f in fetches}


def test_runs_row_records_the_totals(delta_run):
    api, root = delta_run
    [run_row] = read(root, "runs")
    assert run_row["root_total"] == len(api.jobs)
    assert run_row["requests"] == len(api.requests)
    assert run_row["slice"] is None
    assert run_row["status"] == "complete"


def test_payload_keeps_the_search_row(delta_run):
    api, root = delta_run
    job = read(root, "jobs")[0]
    payload = json.loads(job["payload"])
    assert payload["referenznummer"] == job["referenznummer"]
    assert list(payload) == sorted(payload)


def test_cell_that_cannot_be_split_fails_the_run_and_loads_nothing(tmp_path):
    same = {"angebotsart": "1", "befristung": "2", "zeitarbeit": "false", "berufsfeld": "Lager", "branche": "Logistik"}
    api = FakeJobsucheApi([FakeJob(f"99999-{i:07d}-S", 0, same) for i in range(CAP + 1)])
    with pytest.raises(CellTooLarge):
        run(tmp_path, api)
    assert not (tmp_path / "bucket").exists()


def shift(by):
    def hook(name, counts):  # same sum, but the largest value claims `by(count)` Jobs too few
        if len(counts) > 1:
            big, small = max(counts, key=counts.get), min(counts, key=counts.get)
            n = by(counts[big])
            counts[big] -= n
            counts[small] += n
        return counts
    return hook


def test_small_drift_between_facet_and_cell_count_is_tolerated(tmp_path):
    api = FakeJobsucheApi(make_stock(n_delta=25_000), facet_hook=shift(lambda n: 1))  # like 511,795 vs 511,774
    root = run(tmp_path, api)
    assert {j["referenznummer"] for j in read(root, "jobs")} == api.delta_ids()


def test_wrong_facet_sum_fails_the_run_and_loads_nothing(tmp_path):
    api = FakeJobsucheApi(make_stock(n_delta=25_000), facet_hook=shift(lambda n: n // 20))  # 5% off
    with pytest.raises(FacetSumMismatch):
        run(tmp_path, api)
    assert not (tmp_path / "bucket").exists()


def test_payload_hash_is_stable_and_follows_the_content(tmp_path):
    stock = make_stock(n_delta=300, n_old=0)
    first = {j["referenznummer"]: j["payload_hash"] for j in read(run(tmp_path, FakeJobsucheApi(stock), "a"), "jobs")}

    changed = stock[0].referenznummer
    stock[0].content["stellenangebotsTitel"] = "Testjob, neuer Titel"
    for job in stock[1:]:
        job.content = dict(reversed(list(job.content.items())))  # same content, other key order
    second_root = run(tmp_path / "second", FakeJobsucheApi(stock), "b")
    second = {j["referenznummer"]: j["payload_hash"] for j in read(second_root, "jobs")}

    assert second[changed] != first[changed]
    assert {k: v for k, v in second.items() if k != changed} == {k: v for k, v in first.items() if k != changed}
