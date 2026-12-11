"""The Catalog end to end, only through the seam: `run_plan(FakeJobsucheApi, local filesystem destination)`."""

import json
import logging
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from jobsuche.catalog import SLICES, CoverageTooLow, current_catalog, run_plan
from jobsuche.pipeline import DATASET, filesystem_destination
from jobsuche.planner import CAP

from .fake_api import FakeJobsucheApi, make_catalog_stock


def destination(tmp_path: Path):
    return filesystem_destination((tmp_path / "bucket").as_uri())


@pytest.fixture(scope="module")
def two_plans(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("catalog")
    api = FakeJobsucheApi(make_catalog_stock())
    catalogs = []
    for i in (1, 2):
        run_plan(api, destination(tmp), pipelines_dir=str(tmp / f"pipelines-{i}"))
        catalogs.append(current_catalog(destination(tmp)))
    return api, catalogs, tmp / "bucket" / DATASET


def reached(api: FakeJobsucheApi, cells: list[dict]) -> set[str]:
    return set().union(*(api.ids(json.loads(c["params"])) for c in cells))


def test_catalog_covers_all_jobs_and_no_cell_exceeds_the_cap(two_plans):
    api, [first, _], _ = two_plans
    assert {c["kind"] for c in first} == {"slice", "group", "geo"}
    assert all(c["planned_count"] <= CAP for c in first)
    assert len(reached(api, first)) >= 0.995 * len(api.jobs)


def test_slices_are_balanced(two_plans):
    api, [first, _], _ = two_plans
    sizes = [len(reached(api, [c for c in first if c["slice"] == s])) for s in range(SLICES)]
    assert min(sizes) > 0 and max(sizes) <= 1.5 * min(sizes), sizes


def test_low_coverage_fails_and_writes_nothing(tmp_path):
    api = FakeJobsucheApi(make_catalog_stock(n_normal=5_000, n_lost=2_000))
    with pytest.raises(CoverageTooLow):
        run_plan(api, destination(tmp_path), pipelines_dir=str(tmp_path / "pipelines"))
    assert not (tmp_path / "bucket").exists()


def test_second_plan_writes_the_next_version_and_keeps_the_old(two_plans):
    _, [first, second], root = two_plans
    assert {c["catalog_version"] for c in first} == {1}
    assert {c["catalog_version"] for c in second} == {2}
    stored = {r["catalog_version"] for f in root.glob("cells/dt=*/*.parquet") for r in pq.read_table(f).to_pylist()}
    assert stored == {1, 2}


def test_plan_logs_its_request_counts(tmp_path, caplog):
    api = FakeJobsucheApi(make_catalog_stock(n_normal=5_000, n_lost=2_000))
    with caplog.at_level(logging.INFO), pytest.raises(CoverageTooLow):
        run_plan(api, destination(tmp_path), pipelines_dir=str(tmp_path / "pipelines"))
    assert "count requests" in caplog.text and "page requests" in caplog.text
