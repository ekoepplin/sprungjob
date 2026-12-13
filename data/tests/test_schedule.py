"""Which Slice a daily run fetches, and which days were missed (#57).

GitHub's `schedule` fires hours late or not at all, so the Slice can't come from the weekday: a run that
slips past midnight would fetch the next day's Slice, and a late run after a manual one would repeat it.
The rule: the next Slice after the last complete run, at most one run per UTC day.
"""

import datetime as dt
import json
from pathlib import Path
from unittest import mock

import pyarrow.parquet as pq
import pytest

from jobsuche.__main__ import main
from jobsuche.catalog import missed_days, next_slice, run_daily, run_plan
from jobsuche.pipeline import DATASET, RunAborted, filesystem_destination

from .fake_api import FakeJobsucheApi, make_catalog_stock

MONDAY = dt.date(2026, 12, 14)


def at(day: dt.date, hour: int = 12) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, hour, tzinfo=dt.timezone.utc)


def run(slice_: int | None, day: dt.date, status: str = "complete", hour: int = 12) -> dict:
    return {"slice": slice_, "started_at": at(day, hour), "status": status}


# --- the rule, on `runs` rows ----------------------------------------------------------------

def test_first_run_takes_slice_0():
    assert next_slice([], MONDAY) == 0


def test_next_slice_follows_the_last_complete_run_not_the_weekday():
    assert next_slice([run(5, MONDAY - dt.timedelta(days=2))], MONDAY) == 6  # Monday, but Slice 6


def test_slices_wrap_around():
    assert next_slice([run(6, MONDAY - dt.timedelta(days=1))], MONDAY) == 0


def test_newest_complete_run_counts_not_the_highest_slice():
    runs = [run(6, MONDAY - dt.timedelta(days=3)), run(0, MONDAY - dt.timedelta(days=2)),
            run(1, MONDAY - dt.timedelta(days=1))]
    assert next_slice(runs, MONDAY) == 2


def test_any_run_today_means_done_for_today():
    assert next_slice([run(3, MONDAY, hour=1)], MONDAY) is None
    assert next_slice([run(3, MONDAY, status="aborted")], MONDAY) is None  # a block: don't retry the same day


def test_an_aborted_slice_is_retried_the_next_day():
    runs = [run(2, MONDAY - dt.timedelta(days=2)), run(3, MONDAY - dt.timedelta(days=1), status="aborted")]
    assert next_slice(runs, MONDAY) == 3


def test_delta_runs_are_ignored():
    assert next_slice([run(None, MONDAY)], MONDAY) == 0


def test_missed_days_are_utc_days_without_a_complete_run():
    runs = [run(0, MONDAY - dt.timedelta(days=4)), run(1, MONDAY - dt.timedelta(days=3)),
            run(2, MONDAY - dt.timedelta(days=1), status="aborted")]
    assert missed_days(runs, MONDAY) == [MONDAY - dt.timedelta(days=2), MONDAY - dt.timedelta(days=1)]


def test_missed_days_start_at_the_first_run_and_look_back_7_days_at_most():
    assert missed_days([], MONDAY) == []
    assert missed_days([run(0, MONDAY - dt.timedelta(days=1))], MONDAY) == []
    old = [run(0, MONDAY - dt.timedelta(days=30))]
    assert missed_days(old, MONDAY) == [MONDAY - dt.timedelta(days=d) for d in range(7, 0, -1)]


# --- end to end on a local bucket (fake BA) ---------------------------------------------------

def destination(tmp: Path):
    return filesystem_destination((tmp / "bucket").as_uri())


def read(tmp: Path, table: str) -> list[dict]:
    root = tmp / "bucket" / DATASET
    return [r for f in sorted(root.glob(f"{table}/dt=*/*.parquet")) for r in pq.read_table(f).to_pylist()]


def daily(api, tmp: Path, when: dt.datetime, name: str, **kw):
    with mock.patch("jobsuche.catalog._now", return_value=when):
        return run_daily(api, destination(tmp), pipelines_dir=str(tmp / f"pipelines-{name}"), **kw)


@pytest.fixture
def planned(tmp_path):
    stock = make_catalog_stock(n_normal=20_000, n_hard=0)
    run_plan(FakeJobsucheApi(stock), destination(tmp_path), pipelines_dir=str(tmp_path / "pipelines-plan"))
    return stock, tmp_path


def test_a_second_run_on_the_same_utc_day_sends_no_request(planned):
    stock, tmp = planned
    daily(FakeJobsucheApi(stock), tmp, at(MONDAY, 5), "first")
    late = FakeJobsucheApi(stock)
    assert daily(late, tmp, at(MONDAY, 21), "late") is None
    assert late.requests == []
    assert [r["slice"] for r in read(tmp, "runs")] == [0]


def test_a_day_without_run_shifts_the_rotation_instead_of_skipping_a_slice(planned):
    stock, tmp = planned
    daily(FakeJobsucheApi(stock), tmp, at(MONDAY), "mon")
    daily(FakeJobsucheApi(stock), tmp, at(MONDAY + dt.timedelta(days=2), 0), "wed-after-midnight")
    assert sorted(r["slice"] for r in read(tmp, "runs")) == [0, 1]


def test_a_blocked_slice_is_fetched_again_the_next_day(planned):
    stock, tmp = planned
    with pytest.raises(RunAborted):
        daily(FakeJobsucheApi(stock, block_from=5), tmp, at(MONDAY), "blocked")
    assert daily(FakeJobsucheApi(stock), tmp, at(MONDAY, 20), "same-day") is None
    daily(FakeJobsucheApi(stock), tmp, at(MONDAY + dt.timedelta(days=1)), "next-day")
    runs = sorted(read(tmp, "runs"), key=lambda r: r["started_at"])
    assert [(r["slice"], r["status"]) for r in runs] == [(0, "aborted"), (0, "complete")]


def test_a_forced_slice_runs_even_when_today_is_done(planned):
    stock, tmp = planned
    daily(FakeJobsucheApi(stock), tmp, at(MONDAY), "first")
    daily(FakeJobsucheApi(stock), tmp, at(MONDAY, 13), "forced", slice_=4)
    assert sorted(r["slice"] for r in read(tmp, "runs")) == [0, 4]


def test_cli_check_reports_missed_days_to_github_output(planned, monkeypatch, capsys):
    stock, tmp = planned
    monkeypatch.setenv("DLT_DATA_DIR", str(tmp / "dlt"))
    daily(FakeJobsucheApi(stock), tmp, at(MONDAY), "mon")
    out = tmp / "github_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    with mock.patch("jobsuche.catalog._now", return_value=at(MONDAY + dt.timedelta(days=3))):
        main(["check", "--bucket-url", (tmp / "bucket").as_uri()], api=FakeJobsucheApi([]))
    expected = [str(MONDAY + dt.timedelta(days=d)) for d in (1, 2)]
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1]) == {"missed_days": expected, "next_slice": 1}
    assert f"missed_days={','.join(expected)}" in out.read_text()
