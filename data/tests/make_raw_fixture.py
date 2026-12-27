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
from jobsuche.details import run_details
from jobsuche.pipeline import LAYOUT
from esco.pipeline import filesystem_destination as esco_destination, run_esco
from tests.fake_esco import FakeEscoApi
from careers.pipeline import run_careers
from tests import fake_careers

from .fake_api import FakeJobsucheApi, make_catalog_stock

DAY1 = dt.date(2026, 1, 5)

REGIONS = ["Berlin", "Hamburg", "Bayern", "Nordrhein-Westfalen", "Sachsen", "Hessen"]


def synthetic_content(rnd: random.Random, i: int, published: dt.date) -> dict:
    """Payload fields of one synthetic Job (#80). Fill rates sit above the thresholds of the fill-rate
    tests in `_marts__models.yml` (measured on real data, #63); value shapes follow the real API, values
    are invented (the repo is public). Shapes that a plain DuckDB cast must handle are mixed in as in the
    real data: `gehaltsspanneVon/-Bis` as JSON string or number, `homeofficemoeglich` as "true"/"false"."""
    def p(share):
        return rnd.random() < share

    region = rnd.choice(REGIONS)
    city_known = p(0.97)
    locations = [{"adresse": {"land": "Deutschland", "region": region,
                               **({"ort": f"Musterstadt {rnd.randint(1, 40)}", "plz": f"{rnd.randint(10000, 99999)}"}
                                  if city_known else {})},
                  "breite": round(rnd.uniform(47.5, 54.8), 4), "laenge": round(rnd.uniform(6.0, 15.0), 4)}
                 for _ in range(rnd.choice([1, 1, 1, 2, 3]))]
    content = {
        # Titles keep the "Testjob <n>" marker: check_fixture.py refuses any other title (public repo).
        "stellenangebotsTitel": f"Testjob {i}",
        "hauptberuf": f"Testberuf {i % 17}",
        "stellenlokationen": locations,
        "vertragsdauer": rnd.choice(["BEFRISTET", "UNBEFRISTET", "UNBEFRISTET", "KEINE_ANGABE"]),
        "verguetungsangabe": rnd.choice(["STUNDENLOHN", "KEINE_ANGABEN", "JAHRESGEHALT", "MONATSGEHALT"]),
        "eintrittszeitraum": {"von": (published + dt.timedelta(days=rnd.randint(0, 60))).isoformat()},
        "stellenangebotsart": rnd.choice(["ARBEIT"] * 8 + ["AUSBILDUNG", "PRAKTIKUM_TRAINEE"]),
    }
    if p(0.9):
        content["firma"] = f"Beispiel GmbH {i % 500}"
        content["arbeitgeberKundennummerHash"] = f"synthetic-employer-{i % 500:04d}"
    if p(0.25):
        low = rnd.randint(2000, 4000)
        high = low + rnd.randint(200, 1500)
        as_text = p(0.5)
        content["gehaltsspanneVon"] = f"{low}.00" if as_text else low
        content["gehaltsspanneBis"] = f"{high}.50" if as_text else float(high)
        content["artDerVerguetung"] = "GEHALTSSPANNE"
    elif p(0.15):
        content["festgehalt"] = round(rnd.uniform(2000, 5000), 2)
        content["artDerVerguetung"] = "FESTGEHALT"
    if p(0.1):
        content["quereinstiegGeeignet"] = True
    if p(0.92):
        content["arbeitszeitVollzeit"] = p(0.7)
    if p(0.41):  # fill rate on prod 2026-12-17: 41.3 %
        content["homeofficemoeglich"] = rnd.choice(["true", "false"])
    if p(0.64):  # fill rate on prod 2026-12-17: 64.0 %
        content["istGeringfuegigeBeschaeftigung"] = p(0.2)
    return content


def with_content(stock: list, seed: int, today: dt.date) -> list:
    rnd = random.Random(seed)
    for i, job in enumerate(stock):
        job.content = synthetic_content(rnd, i, today - dt.timedelta(days=job.age_days))
    return stock


def destination(out_dir: Path, day: dt.date):
    return dlt.destinations.filesystem(
        bucket_url=out_dir.as_uri(), layout=LAYOUT,
        current_datetime=dt.datetime(day.year, day.month, day.day, 5, 0, tzinfo=dt.timezone.utc))


def noon(day: dt.date) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, 12, tzinfo=dt.timezone.utc)


def ticking(day: dt.date):
    """A clock for jobsuche.pipeline._now that starts at noon and moves 1 s per call, like a real run:
    each page is stamped when it arrives, the cell fetch after its last page (#121)."""
    t = noon(day)
    def now():
        nonlocal t
        t += dt.timedelta(seconds=1)
        return t
    return now


def make_raw_fixture(out_dir: Path) -> Path:
    """(Re)build the fixture under out_dir; returns the path with the tables (out_dir/jobsuche_raw)."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    out_dir = out_dir.resolve()  # bucket_url -> as_uri() must be absolute
    with tempfile.TemporaryDirectory() as pipelines:
        stock = with_content(make_catalog_stock(n_normal=12_000, n_hard=0, seed=7), seed=7, today=DAY1)
        run_plan(FakeJobsucheApi(stock), destination(out_dir, DAY1), pipelines_dir=pipelines)
        with mock.patch("jobsuche.catalog._now", return_value=noon(DAY1)), \
             mock.patch("jobsuche.pipeline._now", side_effect=ticking(DAY1)):  # fetched_at: per page, then fetch
            run_daily(FakeJobsucheApi(stock), destination(out_dir, DAY1), pipelines_dir=pipelines)
        day2 = DAY1 + dt.timedelta(days=7)
        rnd = random.Random(7)
        kept = [j for j in stock if rnd.random() > 0.1]  # ~10 % of the stock is gone on day 2
        new = make_catalog_stock(n_normal=300, n_hard=0, seed=8)
        for job in new:  # own number range: the same ids would collide with day 1's Jobs
            job.referenznummer = job.referenznummer.replace("99999-", "99998-", 1)
        stock2 = kept + with_content(new, seed=8, today=day2)
        with mock.patch("jobsuche.catalog._now", return_value=noon(day2)), \
             mock.patch("jobsuche.pipeline._now", side_effect=ticking(day2)):  # fetched_at: per page, then fetch
            run_daily(FakeJobsucheApi(stock2), destination(out_dir, day2), pipelines_dir=pipelines, slice_=0)
        # details backfill (#141) over the day-2 stock, so the fixture carries job_details/detail_progress
        run_details(FakeJobsucheApi(stock2), destination(out_dir, day2), 3_000, pipelines_dir=pipelines)
        # ESCO (#184): one complete run of the pinned version, one incomplete run (runs row only)
        run_esco(FakeEscoApi("v1.2.1"), "v1.2.1", esco_destination(out_dir.as_uri()), pipelines_dir=pipelines)
        run_esco(FakeEscoApi("v1.2.1", total=99), "v1.2.1", esco_destination(out_dir.as_uri()),
                 pipelines_dir=pipelines)
        # careers (#215): every ATS adapter once, two days; day 2 drops, changes and adds postings and
        # blocks one source (tests/fake_careers.py). Same dt= days as the Jobsuche runs.
        for n, day in ((fake_careers.DAY1, DAY1), (fake_careers.DAY2, day2)):
            with mock.patch("careers.pipeline.adapters", return_value=fake_careers.fetchers(n)), \
                 mock.patch("careers.pipeline._now", return_value=noon(day)):
                run_careers(None, fake_careers.SOURCES, destination(out_dir, day), pipelines_dir=pipelines)
    return out_dir / "jobsuche_raw"  # dlt adds the dataset folder


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path("../transformations/testdata/raw").resolve()
    print(f"fixture written to {make_raw_fixture(target)}")
