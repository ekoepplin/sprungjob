"""The daily run end to end, only through the seam: `run_plan`, then `run_daily(FakeJobsucheApi, local bucket)`."""

import datetime as dt
import json
import random
from collections import Counter
from pathlib import Path
from unittest import mock

import pyarrow.parquet as pq
import pytest

from jobsuche.__main__ import main
from jobsuche.api import ApiBlocked
from jobsuche.catalog import NoCatalog, current_catalog, run_daily, run_plan
from jobsuche.pipeline import DATASET, RunAborted, filesystem_destination
from jobsuche.planner import CAP

from .fake_api import CITIES, FakeJob, FakeJobsucheApi, make_catalog_stock

MONDAY = dt.date(2026, 12, 14)


def destination(tmp: Path):
    return filesystem_destination((tmp / "bucket").as_uri())


def read(tmp: Path, table: str) -> list[dict]:
    root = tmp / "bucket" / DATASET
    return [r for f in sorted(root.glob(f"{table}/dt=*/*.parquet")) for r in pq.read_table(f).to_pylist()]


def daily(api, tmp: Path, day: dt.date, name: str, **kw):
    """A daily run as if started at noon UTC on `day`."""
    noon = dt.datetime(day.year, day.month, day.day, 12, tzinfo=dt.timezone.utc)
    with mock.patch("jobsuche.catalog._now", return_value=noon):
        return run_daily(api, destination(tmp), pipelines_dir=str(tmp / f"pipelines-{name}"), **kw)


@pytest.fixture(scope="module")
def week(tmp_path_factory):
    """One plan, then 7 daily runs Mon..Sun on one bucket. Returns the requests each run sent."""
    tmp = tmp_path_factory.mktemp("week")
    api = FakeJobsucheApi(make_catalog_stock())
    run_plan(api, destination(tmp), pipelines_dir=str(tmp / "pipelines-plan"))
    sent = []
    for i in range(7):
        before = len(api.requests)
        daily(api, tmp, MONDAY + dt.timedelta(days=i), f"day{i}")
        sent.append(len(api.requests) - before)
    return api, tmp, sent


def test_seven_days_fetch_the_delta_daily_and_every_cell_exactly_once(week):
    api, tmp, _ = week
    catalog, fetches, jobs = current_catalog(destination(tmp)), read(tmp, "fetches"), read(tmp, "jobs")
    by_run = {}
    for f in fetches:
        by_run.setdefault(f["run_id"], []).append(f)
    assert len(by_run) == 7
    for run_fetches in by_run.values():  # every run fetched the whole Delta
        run_ids = {f["fetch_id"] for f in run_fetches if f["kind"] == "delta"}
        assert {j["referenznummer"] for j in jobs if j["fetch_id"] in run_ids} == api.delta_ids()
    fetched = Counter(f["cell_id"] for f in fetches if f["kind"] != "delta")
    assert set(fetched) == {c["cell_id"] for c in catalog}
    assert set(fetched.values()) == {1}
    assert len({j["referenznummer"] for j in jobs}) >= 0.995 * len(api.jobs)


def test_runs_rows_match_the_data(week):
    _, tmp, sent = week
    runs = sorted(read(tmp, "runs"), key=lambda r: r["started_at"])
    fetches = read(tmp, "fetches")
    assert [r["slice"] for r in runs] == list(range(7))
    assert [r["requests"] for r in runs] == sent
    for r in runs:
        assert r["catalog_version"] == 1 and r["status"] == "complete" and r["root_total"] == 60_500
        kinds = {f["kind"] for f in fetches if f["run_id"] == r["run_id"]}
        assert "delta" in kinds and kinds <= {"delta", "slice", "group", "geo"}


def grow(stock: list[FakeJob], params: dict, n: int) -> list[FakeJob]:
    """`n` new Jobs inside the Cell `params`, spread over its unfiltered facets so it can be split again."""
    rnd = random.Random(7)
    choices = {"angebotsart": list("1234"), "befristung": list("123"), "zeitarbeit": ["true", "false"],
               "berufsfeld": ["Verkauf", "Lager", "Pflege", "Büro", "Bau", "IT"],
               "branche": ["Handel", "Logistik", "Gesundheit"]}
    extra = []
    for i in range(n):
        facets = {k: params.get(k) or rnd.choice(v) for k, v in choices.items()}
        facets |= {"arbeitszeit": ["vz"], "wo": rnd.choice(CITIES)}
        extra.append(FakeJob(f"99999-{9_000_000 + i:07d}-S", rnd.randint(2, 60), facets))
    return stock + extra


def test_a_grown_cell_is_resplit_into_a_new_catalog_version(tmp_path):
    stock = make_catalog_stock()
    run_plan(FakeJobsucheApi(stock), destination(tmp_path), pipelines_dir=str(tmp_path / "pipelines-plan"))
    v1 = current_catalog(destination(tmp_path))
    big = max((c for c in v1 if c["kind"] == "slice"), key=lambda c: c["planned_count"])
    params = json.loads(big["params"])
    assert len(params) < 5  # an unfiltered facet is left to split on

    api = FakeJobsucheApi(grow(stock, params, CAP - big["planned_count"] + 1_500))
    assert len(api._hits(params)) > CAP
    daily(api, tmp_path, MONDAY, "grown", slice_=big["slice"])

    v2 = current_catalog(destination(tmp_path))
    assert {c["catalog_version"] for c in v2} == {2}
    assert big["cell_id"] not in {c["cell_id"] for c in v2}
    assert {c["cell_id"] for c in v1} - {big["cell_id"]} <= {c["cell_id"] for c in v2}
    assert all(c["planned_count"] <= CAP for c in v2 if c["kind"] == "slice")
    jobs = {j["referenznummer"] for j in read(tmp_path, "jobs")}
    assert {j.referenznummer for j in api._hits(params)} <= jobs  # all Jobs of the grown Cell fetched
    [run] = read(tmp_path, "runs")
    assert run["catalog_version"] == 2 and run["slice"] == big["slice"]
    assert big["cell_id"] not in {f["cell_id"] for f in read(tmp_path, "fetches")}  # the 1-page probe isn't kept


def test_no_catalog_fails_before_any_request(tmp_path):
    api = FakeJobsucheApi(make_catalog_stock(n_normal=1_000, n_hard=0))
    with pytest.raises(NoCatalog, match="run `plan` first"):
        daily(api, tmp_path, MONDAY, "none")
    assert api.requests == []


def test_a_block_keeps_the_fetched_rows_and_writes_no_new_catalog(tmp_path):
    stock = make_catalog_stock()
    run_plan(FakeJobsucheApi(stock), destination(tmp_path), pipelines_dir=str(tmp_path / "pipelines-plan"))
    with pytest.raises(RunAborted):
        daily(FakeJobsucheApi(stock, block_from=30), tmp_path, MONDAY, "blocked")
    [run] = read(tmp_path, "runs")
    assert run["status"] == "aborted" and run["requests"] == 30
    assert read(tmp_path, "jobs")
    assert {c["catalog_version"] for c in current_catalog(destination(tmp_path))} == {1}


def test_cli_plan_then_daily(tmp_path, monkeypatch):
    monkeypatch.setenv("DLT_DATA_DIR", str(tmp_path / "dlt"))
    api = FakeJobsucheApi(make_catalog_stock(n_normal=20_000))
    bucket = ["--bucket-url", (tmp_path / "bucket").as_uri()]
    main(["plan", *bucket], api=api)
    main(["daily", *bucket], api=api)
    assert read(tmp_path, "cells") and len(read(tmp_path, "runs")) == 1


def test_a_block_during_plan_writes_nothing(tmp_path):
    with pytest.raises(ApiBlocked):
        run_plan(FakeJobsucheApi(make_catalog_stock(), block_from=10), destination(tmp_path),
                 pipelines_dir=str(tmp_path / "pipelines"))
    assert not (tmp_path / "bucket").exists()
