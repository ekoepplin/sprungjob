"""Catalog: Cells that together cover every Job in the Jobsuche, planned once, stored with a version.

docs/sources/jobsuche.md §11 (partition plan), ADR 0005. Most Jobs split into exact, disjoint Cells
(`kind = slice`). A hard parent that no single-valued facet gets under 10k is covered by a fallback chain,
measured by fetching: overlapping facet (`group` per value) -> the parent's newest 10k (`group`) -> geo
circles (`geo`, presence only). Cells go into 7 Slices balanced by planned Job count.

Daily run (`run_daily`): the Delta + the next Slice after the last complete run, at most one run per UTC day,
so 7 daily runs fetch every Cell once. Not the weekday: GitHub's `schedule` fires hours late or not at all
(#57), and a late run must neither skip nor repeat a Slice. A missed day shifts the rotation by one day.
A `slice` Cell that grew past 10k is re-split on the spot, which writes the next `catalog_version`.
"""

import datetime as dt
import io
import json
import logging
import tempfile
import uuid

import dlt
import pyarrow.parquet as pq

from .api import ApiBlocked, JobsucheApi
from .pipeline import (
    DATASET,
    DELTA,
    PIPELINE_NAME,
    RunAborted,
    _CountingApi,
    _now,
    fetch_cell,
    load,
)
from .planner import CAP, OVERLAP_FACETS, Cell, PlanError, _best_split, count, plan

log = logging.getLogger(__name__)

SLICES = 7
MISSED_WINDOW = 7  # days `check` looks back
MIN_COVERAGE = 0.995
CIRCLES = ["Kiel", "Rostock", "Hamburg", "Berlin", "Hannover", "Münster", "Köln", "Kassel", "Leipzig", "Dresden",
           "Frankfurt am Main", "Nürnberg", "Saarbrücken", "Stuttgart", "München", "Freiburg im Breisgau",
           "Regensburg"]


class CoverageTooLow(PlanError):
    pass


class NoCatalog(RuntimeError):
    pass


def _fallback(api: JobsucheApi, params: dict, n: int, facets: dict) -> tuple[list[tuple[str, Cell]], int]:
    """Cover one hard parent: add fallback steps while Jobs are missing. Returns its Cells and the Jobs reached."""
    steps = []
    overlap = _best_split(facets, n, set(params), OVERLAP_FACETS, exact=False)
    if overlap:
        name, _, counts = overlap
        steps.append([("group", Cell({**params, name: value}, 0)) for value in counts])
    steps.append([("group", Cell(params, 0))])  # the parent's newest 10k
    steps.append([("geo", Cell({**params, "wo": city, "umkreis": "200"}, 0)) for city in CIRCLES])

    cells, seen = [], set()
    for step in steps:
        if len(seen) >= n:
            break
        for kind, cell in step:
            jobs, fetch, blocked = fetch_cell(api, cell, "plan", "plan", kind)
            if blocked:
                raise ApiBlocked(f"BA blocked the plan while fetching {dict(cell.params)}; nothing written")
            seen |= {j["referenznummer"] for j in jobs}
            cells.append((kind, Cell(cell.params, min(fetch["reported_count"], CAP))))
    return cells, len(seen)


def _cover(api: JobsucheApi, params: dict) -> list[tuple[str, Cell]]:
    """Re-split one grown Cell with the same rules as `run_plan`: exact Cells, fallback for hard ones."""
    p = plan(api, params, keep_hard=True)
    cells = [("slice", c) for c in p.cells]
    for hard_params, n, facets in p.hard:
        cells += _fallback(api, hard_params, n, facets)[0]
    return cells


def _row(version: int, s: int, kind: str, cell: Cell) -> dict:
    return {"catalog_version": version, "cell_id": cell.cell_id, "slice": s, "kind": kind,
            "params": json.dumps(dict(cell.params), ensure_ascii=False, sort_keys=True), "planned_count": cell.count}


def _assign(units: list[tuple[int, list[tuple[str, Cell]]]]) -> list[tuple[int, str, Cell]]:
    """Largest unit first into the currently smallest Slice. A unit's Cells stay together."""
    load, out = [0] * SLICES, []
    for weight, cells in sorted(units, key=lambda u: -u[0]):
        s = load.index(min(load))
        load[s] += weight
        out += [(s, kind, cell) for kind, cell in cells]
    return out


def _pipeline(destination, pipelines_dir: str | None):
    return dlt.pipeline(pipeline_name=PIPELINE_NAME, destination=destination, dataset_name=DATASET,
                        pipelines_dir=pipelines_dir)


def _completed(destination, table: str, columns: list[str] | None = None) -> list[dict]:
    """Rows of `table` from completed loads (`_dlt_loads.status = 0`); only `columns` if given."""
    with tempfile.TemporaryDirectory() as tmp:
        client = _pipeline(destination, tmp).destination_client()
        fs, root = client.fs_client, client.dataset_path.rstrip("/")
        done = {json.loads(line)["load_id"] for f in fs.glob(f"{root}/_dlt_loads/*.jsonl")
                for line in fs.read_text(f).splitlines() if line and json.loads(line)["status"] == 0}
        # Whole file in one request: an open gcsfs handle starts a prefetch task that is left pending
        # on close ("ERROR asyncio: Task was destroyed but it is pending!" in every daily run).
        if columns is None:
            return [r for f in fs.glob(f"{root}/{table}/dt=*/*.parquet")
                    for r in pq.read_table(io.BytesIO(fs.cat_file(f))).to_pylist() if r["_dlt_load_id"] in done]
        # Only some columns: range reads of those column chunks, not the whole file. job_details carries
        # ~1.4 KB of payload per row; reading 1M rows whole every run would be GBs of GCS egress a day.
        # cache_type="none": no read-ahead task, so no pending-task error on close (see above).
        rows = []
        for f in fs.glob(f"{root}/{table}/dt=*/*.parquet"):
            with fs.open(f, "rb", cache_type="none") as handle:
                rows += [r for r in pq.read_table(handle, columns=[*columns, "_dlt_load_id"]).to_pylist()
                         if r["_dlt_load_id"] in done]
        return rows


def _newest(destination) -> tuple[int | None, list[dict]]:
    """The newest `catalog_version` among completed loads and its rows."""
    rows = _completed(destination, "cells")
    version = max((r["catalog_version"] for r in rows), default=None)
    return version, [r for r in rows if r["catalog_version"] == version]


def _daily_runs(destination) -> list[dict]:
    """`runs` rows of daily runs (`slice` set; Delta-only runs have none), complete or aborted."""
    return [r for r in _completed(destination, "runs") if r["slice"] is not None]


def next_slice(runs: list[dict], today: dt.date) -> int | None:
    """The Slice after the newest complete daily run; None if any daily run started today (UTC).

    An aborted run (block) counts as today's run, so BA isn't hit again the same day, but not as complete,
    so its Slice is fetched again the next day.
    """
    daily = [r for r in runs if r["slice"] is not None]
    if any(r["started_at"].date() == today for r in daily):
        return None
    complete = [r for r in daily if r["status"] == "complete"]
    if not complete:
        return 0
    return (max(complete, key=lambda r: r["started_at"])["slice"] + 1) % SLICES


def missed_days(runs: list[dict], today: dt.date) -> list[dt.date]:
    """UTC days before today without a complete daily run, from the first one on, at most `MISSED_WINDOW` back."""
    daily = [r for r in runs if r["slice"] is not None]
    if not daily:
        return []
    done = {r["started_at"].date() for r in daily if r["status"] == "complete"}
    first = max(min(r["started_at"].date() for r in daily), today - dt.timedelta(days=MISSED_WINDOW))
    return [d for d in (first + dt.timedelta(days=i) for i in range((today - first).days)) if d not in done]


def run_check(api: JobsucheApi, destination) -> dict:
    """Days missed and the Slice the next daily run would fetch. Reads the bucket only, no BA request."""
    runs, today = _daily_runs(destination), _now().date()
    status = {"missed_days": [str(d) for d in missed_days(runs, today)], "next_slice": next_slice(runs, today)}
    log.info("Check: %s", status)
    return status


def current_catalog(destination) -> list[dict]:
    """The Cells of the newest Catalog version; empty when no Catalog exists."""
    return _newest(destination)[1]


def run_plan(api: JobsucheApi, destination, pipelines_dir: str | None = None):
    """Plan the Catalog and load it as table `cells` with `catalog_version` = newest + 1.

    Coverage below `MIN_COVERAGE` raises `CoverageTooLow` before anything is written; so does a block.
    """
    api = _CountingApi(api)
    p = plan(api, {}, keep_hard=True)
    units = [(c.count, [("slice", c)]) for c in p.cells]
    reached = 0
    for params, n, facets in p.hard:
        cells, r = _fallback(api, params, n, facets)
        log.info("Hard Cell %s: %s Jobs, %s reached with %s fallback Cells", params, n, r, len(cells))
        units.append((n, cells))
        reached += r
    coverage = (sum(c.count for c in p.cells) + reached) / p.root_count
    log.info("Plan: %s count requests, %s page requests, coverage %.4f of %s Jobs", p.requests,
             api.requests - p.requests, coverage, p.root_count)
    if coverage < MIN_COVERAGE:
        raise CoverageTooLow(f"the Catalog covers {coverage:.2%} of {p.root_count} Jobs (< {MIN_COVERAGE:.1%})")

    version = (_newest(destination)[0] or 0) + 1
    rows = [_row(version, s, kind, cell) for s, kind, cell in _assign(units)]
    log.info("Catalog version %s: %s Cells in %s Slices", version, len(rows), SLICES)
    return load(destination, pipelines_dir, {"cells": rows})


def run_daily(api: JobsucheApi, destination, pipelines_dir: str | None = None, slice_: int | None = None):
    """Fetch the Delta and the next Slice (`next_slice`), load `jobs`, `fetches`, `runs` (and `cells` after a
    re-split) as one load. Returns None without any request if a daily run already started today (UTC).

    `slice_` forces a Slice and runs even if today is done (re-runs by hand, fixtures).
    No Catalog -> `NoCatalog` before any request. A block keeps what was fetched, `runs.status = aborted`, no new
    Catalog version, then `RunAborted`.
    """
    version, catalog = _newest(destination)
    if version is None:
        raise NoCatalog("no Catalog in the destination: run `plan` first")
    s = slice_ if slice_ is not None else next_slice(_daily_runs(destination), _now().date())
    if s is None:
        log.info("Daily run skipped: a daily run already started today (UTC)")
        return None
    api = _CountingApi(api)
    run_id, started_at = uuid.uuid4().hex, _now()
    root_total, blocked, jobs, fetches, grown = None, False, [], [], []

    def fetch(kind: str, cell: Cell, stop_above: int | None = None) -> dict:
        nonlocal blocked
        cell_jobs, f, blocked = fetch_cell(api, cell, run_id, f"{run_id}-{len(fetches):04d}", kind, stop_above)
        if stop_above is None or f["reported_count"] is None or f["reported_count"] <= stop_above:
            jobs.extend(cell_jobs)
            fetches.append(f)
        return f

    try:
        root_total = count(api, {})["maxErgebnisse"]
        todo = [("delta", c) for c in plan(api, DELTA).cells]
        todo += [(r["kind"], Cell(json.loads(r["params"]), r["planned_count"])) for r in catalog if r["slice"] == s]
        log.info("Daily run: catalog version %s, Slice %s, %s Cells", version, s, len(todo))
        for kind, cell in todo:
            f = fetch(kind, cell, CAP if kind == "slice" else None)
            if blocked:
                break
            if kind == "slice" and f["reported_count"] > CAP:
                log.info("Cell %s grew to %s Jobs: re-split", dict(cell.params), f["reported_count"])
                subs = _cover(api, dict(cell.params))
                grown.append((cell, subs))
                for sub_kind, sub in subs:
                    fetch(sub_kind, sub)
                    if blocked:
                        break
                if blocked:
                    break
    except ApiBlocked:
        blocked = True

    tables = {"jobs": jobs, "fetches": fetches}
    if grown and not blocked:
        gone = {cell.cell_id for cell, _ in grown}
        version += 1
        keep = [r for r in catalog if r["cell_id"] not in gone]  # drop dlt's columns, keep the Cell's
        tables["cells"] = [{**{k: v for k, v in r.items() if not k.startswith("_dlt")}, "catalog_version": version}
                           for r in keep]
        tables["cells"] += [_row(version, s, kind, sub) for _, subs in grown for kind, sub in subs]
        log.info("Catalog version %s: %s grown Cells re-split", version, len(grown))
    tables["runs"] = [{"run_id": run_id, "started_at": started_at, "root_total": root_total, "slice": s,
                       "catalog_version": version, "requests": api.requests,
                       "status": "aborted" if blocked else "complete"}]
    log.info("Fetched %s rows, %s unique Jobs, %s requests, %.0f s", len(jobs),
             len({j["referenznummer"] for j in jobs}), api.requests, (_now() - started_at).total_seconds())
    info = load(destination, pipelines_dir, tables)
    if blocked:
        raise RunAborted(f"BA blocked run {run_id} after {api.requests} requests; loaded {len(jobs)} rows")
    return info
