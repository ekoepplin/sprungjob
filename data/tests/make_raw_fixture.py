"""The synthetic raw fixture (issue #45): the real pipeline against the fake API, on local disk.

Run from data/: `uv run python -m tests.make_raw_fixture [out_dir]` (default ../transformations/testdata/raw).
Two simulated days, one week apart (same Slice, so the same Cells are fetched again):

- day 1 (2026-01-05): plan the Catalog over 12,000 synthetic Jobs, then a daily run;
- day 2 (2026-01-12): ~10 % of the stock is gone, 300 new Jobs are added, then a daily run.

No network, no GCP: tests.fake_api stands in for BA; dlt's filesystem destination writes parquet to
local disk, and its `current_datetime` sets the `dt=` partition per day. Synthetic data only.
"""

import datetime as dt
import random
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

import dlt

from jobsuche.catalog import run_daily, run_plan
from jobsuche.pipeline import LAYOUT

from .fake_api import FakeJobsucheApi, make_catalog_stock

DAY1 = dt.date(2026, 1, 5)


def destination(out_dir: Path, day: dt.date):
    return dlt.destinations.filesystem(
        bucket_url=out_dir.as_uri(), layout=LAYOUT,
        current_datetime=dt.datetime(day.year, day.month, day.day, 5, 0, tzinfo=dt.timezone.utc))


def noon(day: dt.date) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, 12, tzinfo=dt.timezone.utc)


def make_raw_fixture(out_dir: Path) -> Path:
    """(Re)build the fixture under out_dir; returns the path with the tables (out_dir/jobsuche_raw)."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    out_dir = out_dir.resolve()  # bucket_url -> as_uri() must be absolute
    with tempfile.TemporaryDirectory() as pipelines:
        stock = make_catalog_stock(n_normal=12_000, n_hard=0, seed=7)
        run_plan(FakeJobsucheApi(stock), destination(out_dir, DAY1), pipelines_dir=pipelines)
        with mock.patch("jobsuche.catalog._now", return_value=noon(DAY1)):
            run_daily(FakeJobsucheApi(stock), destination(out_dir, DAY1), pipelines_dir=pipelines)
        day2 = DAY1 + dt.timedelta(days=7)
        rnd = random.Random(7)
        kept = [j for j in stock if rnd.random() > 0.1]  # ~10 % of the stock is gone on day 2
        stock2 = kept + make_catalog_stock(n_normal=300, n_hard=0, seed=8)
        with mock.patch("jobsuche.catalog._now", return_value=noon(day2)):
            run_daily(FakeJobsucheApi(stock2), destination(out_dir, day2), pipelines_dir=pipelines, slice_=0)
    return out_dir / "jobsuche_raw"  # dlt adds the dataset folder


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path("../transformations/testdata/raw").resolve()
    print(f"fixture written to {make_raw_fixture(target)}")
