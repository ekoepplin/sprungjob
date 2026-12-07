"""A run that hits X-API-BLOCKED stops cleanly: keeps what it fetched, `runs.status = aborted`, exits non-zero."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from jobsuche.api import JobsucheApi
from jobsuche.pipeline import RunAborted, run_delta, filesystem_destination

from .fake_api import FakeJobsucheApi, make_stock
from .test_delta_run import read, run


def loads(root: Path) -> list[dict]:
    return [json.loads(line) for f in sorted(root.glob("_dlt_loads/*.jsonl")) for line in f.read_text().splitlines()]


class RowCounter(JobsucheApi):
    """Wraps an api, records every request's params (the fake pops `size`/`page`) and counts fetched rows."""

    def __init__(self, api: JobsucheApi):
        self.api, self.params, self.rows = api, [], 0

    @property
    def requests(self):
        return self.api.requests

    def search(self, params):
        self.params.append(dict(params))
        status, headers, body = self.api.search(params)
        if params.get("size") == 500:
            self.rows += len(body.get("ergebnisliste") or [])
        return status, headers, body


def first_page_3_request(tmp_path: Path, stock) -> int:
    counter = RowCounter(FakeJobsucheApi(stock))
    run(tmp_path / "ref", counter, "ref")
    return next(i for i, p in enumerate(counter.params, start=1) if p.get("page") == 3)


def test_block_mid_paging_loads_what_was_fetched_and_aborts(tmp_path):
    stock = make_stock(n_delta=25_000)
    n = first_page_3_request(tmp_path, stock)
    api = FakeJobsucheApi(stock, block_from=n)
    counter = RowCounter(api)
    with pytest.raises(RunAborted):
        run(tmp_path, counter)
    root = tmp_path / "bucket" / "jobsuche_raw"
    assert len(api.requests) == n
    assert len(read(root, "jobs")) == counter.rows > 0
    fetches = read(root, "fetches")
    cut = [f for f in fetches if not f["complete"]]
    assert len(cut) == 1 and cut[0]["fetched_rows"] == 1000
    assert sum(f["complete"] for f in fetches) == len(fetches) - 1
    [run_row] = read(root, "runs")
    assert run_row["status"] == "aborted"
    assert run_row["requests"] == n
    assert [load["status"] for load in loads(root)] == [0]


def test_block_on_the_first_request_loads_only_the_run_row(tmp_path):
    api = FakeJobsucheApi(make_stock(n_delta=300, n_old=0), block_from=1)
    with pytest.raises(RunAborted):
        run(tmp_path, api)
    root = tmp_path / "bucket" / "jobsuche_raw"
    assert len(api.requests) == 1
    assert read(root, "jobs") == []
    assert read(root, "fetches") == []
    [(status, requests, root_total)] = [(r["status"], r["requests"], r["root_total"]) for r in read(root, "runs")]
    assert (status, requests, root_total) == ("aborted", 1, None)
    assert len(loads(root)) == 1


def test_a_blocked_run_exits_non_zero(tmp_path):
    code = """
import sys
from jobsuche.pipeline import run_delta, filesystem_destination
from tests.fake_api import FakeJobsucheApi, make_stock

bucket = sys.argv[1]
run_delta(FakeJobsucheApi(make_stock(n_delta=300, n_old=0), block_from=1),
          filesystem_destination(bucket), pipelines_dir=sys.argv[2])
"""
    data_dir = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path / "bucket"), str(tmp_path / "pipelines")],
        cwd=data_dir, capture_output=True, text=True)
    assert proc.returncode != 0
    assert "RunAborted" in proc.stderr


def test_other_exception_mid_run_loads_nothing(tmp_path):
    class Boom(JobsucheApi):
        def __init__(self, api: JobsucheApi, n: int):
            self.api, self.n = api, n

        @property
        def requests(self):
            return self.api.requests

        def search(self, params):
            if len(self.api.requests) + 1 >= self.n:
                raise RuntimeError("boom")
            return self.api.search(params)

    n = first_page_3_request(tmp_path, make_stock(n_delta=25_000))
    api = FakeJobsucheApi(make_stock(n_delta=25_000))
    with pytest.raises(RuntimeError) as exc:
        run(tmp_path, Boom(api, n))
    assert not isinstance(exc.value, RunAborted)
    assert loads(tmp_path / "bucket" / "jobsuche_raw") == []