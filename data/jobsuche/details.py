"""Job details backfill (#141): one detail request per Job (`pc/v4/jobdetails`), budgeted and resumable.

Three passes per run, in this order:
- `new`: the Delta of career-changer Jobs (`quereinstieg=true` + `veroeffentlichtseit=1`), at most once per UTC day;
- `backfill`: the remaining career-changer Jobs, Cells planned like the Catalog but scoped to `quereinstieg=true`;
- `stock` (phase 2, #166): all other Jobs, taken from our own search dump (`jobs`), no search request to BA.
  Only Jobs seen in the last ACTIVE_DAYS, newest first sighting first, so new Jobs come before the old stock.

The payload is stored unchanged (owner decision 2026-12-18: no masking in the first iteration; the PII fields are
identified in the data contract, masking is a later iteration). Progress is the raw tables themselves:
`detail_progress` marks completed units (a Delta day, a Cell), `job_details` holds one row per fetched Job.
A block (ApiBlocked) loads what was fetched, writes `detail_progress.status = aborted`, and raises RunAborted.

A Job is fetched once: every refnr with an `ok` or `http_404` row is skipped, in later runs and within the run
(the Delta Jobs are also in the backfill Cells). Other statuses (5xx) are retried by a later run, and so is a
Job whose request got no response at all (no row; the client retries first, and gives up like a block when BA
stops answering). `daily_cap`
limits the detail requests per UTC day across all runs, so the BA load doesn't depend on how many schedule
slots GitHub actually fires. The result says whether another run today has work (`more`): the workflow then
starts the next run itself, since GitHub fires only a few of the schedule slots.
"""

import datetime as dt
import logging
import uuid
from typing import Any, NamedTuple

import dlt

from .api import ApiBlocked, NoResponse
from .catalog import _cover, _completed
from .pipeline import DELTA, PAGE_SIZE, PIPELINE_NAME, filesystem_destination, load, payload_and_hash
from .planner import CAP, Cell, plan

log = logging.getLogger(__name__)

QC = {"quereinstieg": "true"}
DETAILS_DATASET = "jobsuche_raw"  # same dataset as the search tables


def _detail_payload_rows(api, refnrs, run_id: str, fetch_id: str, priority: str) -> tuple[list[dict], bool]:
    """Fetch each refnr's detail once. Returns rows and whether a block cut the pass short."""
    rows, blocked = [], False
    fetched_at = dt.datetime.now(dt.timezone.utc)
    for refnr in refnrs:
        try:
            status, _, body = api.detail(refnr)
        except ApiBlocked:  # also ConnectionLost: BA stopped answering
            blocked = True
            break
        except NoResponse:  # no row: not final, so a later run fetches it
            log.warning("No response for the detail of %s; skipped", refnr)
            continue
        payload, payload_hash, _ = payload_and_hash(body)
        rows.append({"referenznummer": refnr, "run_id": run_id, "fetch_id": fetch_id, "priority": priority,
                     "status": "ok" if status == 200 else f"http_{status}", "fetched_at": fetched_at,
                     "payload": payload, "payload_hash": payload_hash})
        if status == 404:  # Job removed since the search: still a row, `status` says so
            log.info("Detail 404 for %s", refnr)
    return rows, blocked


def _page_refnrs(api, cell: Cell, start_page: int) -> tuple[list[str], int, bool]:
    """Page through one Cell's search results. Returns its refnrs from `start_page`, the last page done, blocked."""
    refnrs, page, blocked = [], start_page, False
    while True:
        try:
            status, _, body = api.search({**cell.params, "size": PAGE_SIZE, "page": page})
        except ApiBlocked:
            blocked = True
            break
        if status != 200:
            raise RuntimeError(f"HTTP {status} for Cell {dict(cell.params)} page {page}")
        rows = body.get("ergebnisliste") or []
        refnrs += [r["referenznummer"] for r in rows]
        reported = body["maxErgebnisse"]
        if len(rows) < PAGE_SIZE or page * PAGE_SIZE >= min(reported, CAP):
            break
        page += 1
    return refnrs, page, blocked


KNOWN_STATUSES = {"ok", "http_404"}  # a final answer; anything else is retried by a later run


def _final(rows: list[dict]) -> int:
    return sum(1 for r in rows if r["status"] in KNOWN_STATUSES)


ACTIVE_DAYS = 8  # the Catalog sees every Job once a week; a Job not seen for longer is likely removed


def _stock(destination, now: dt.datetime) -> list[str]:
    """refnrs from the search dump that are still active, newest first sighting first."""
    first: dict[str, dt.datetime] = {}
    last: dict[str, dt.datetime] = {}
    for r in _completed(destination, "jobs", columns=["referenznummer", "fetched_at"]):
        refnr, at = r["referenznummer"], r["fetched_at"]
        if refnr not in first or at < first[refnr]:
            first[refnr] = at
        if refnr not in last or at > last[refnr]:
            last[refnr] = at
    active = [refnr for refnr, at in last.items() if at >= now - dt.timedelta(days=ACTIVE_DAYS)]
    return sorted(active, key=lambda refnr: first[refnr], reverse=True)


def _fetched(destination, today: dt.date) -> tuple[set[str], int]:
    """refnrs that already have a final detail row, and the number of detail requests made today (UTC)."""
    rows = _completed(destination, "job_details", columns=["referenznummer", "status", "fetched_at"])
    known = {r["referenznummer"] for r in rows if r["status"] in KNOWN_STATUSES}
    return known, sum(1 for r in rows if r["fetched_at"].date() == today)


class DetailsRun(NamedTuple):
    info: Any  # dlt load info
    more: bool  # this run used its whole budget and today's cap has room: another run today has work


def run_details(api, destination, budget: int, pipelines_dir: str | None = None, daily_cap: int | None = None):
    """Fetch up to `budget` details (Delta first, then backfill, then stock), load `job_details` + `detail_progress`.

    With `daily_cap`, the budget shrinks to what is left of the cap today; a run with nothing left returns None
    without any BA request. Without `daily_cap`, `more` is always False: chaining runs needs a daily bound.
    """
    run_id, started_at = uuid.uuid4().hex, dt.datetime.now(dt.timezone.utc)
    today = started_at.date()

    known, today_count = _fetched(destination, today)
    if daily_cap is not None:
        budget = min(budget, daily_cap - today_count)
        log.info("Daily cap %s: %s detail requests today, budget for this run %s", daily_cap, today_count, budget)
        if budget <= 0:
            return None

    progress = _completed(destination, "detail_progress")
    # An aborted Delta day counts as done (the block rule), like the daily run's slice logic.
    done_keys = {p["key"] for p in progress if p["status"] == "complete"}
    delta_key = f"delta-{today.isoformat()}"

    details, progress_rows, blocked = [], [], False
    requests = 0

    def track(key: str, kind: str, status: str, fetched: int = 0) -> None:
        progress_rows.append({"run_id": run_id, "key": key, "kind": kind, "status": status,
                              "fetched": fetched, "started_at": started_at})

    # Pass 1: the Delta of career-changer Jobs, once per UTC day.
    if delta_key not in done_keys:
        delta_params = {**QC, **DELTA}
        refnrs, page, blocked = _page_refnrs(api, Cell(delta_params, 0), 1)
        requests += page
        if blocked:
            track(delta_key, "delta", "aborted")
        else:
            todo = [r for r in dict.fromkeys(refnrs) if r not in known]
            rows, blocked = _detail_payload_rows(api, todo[:budget], run_id, f"{run_id}-delta", "new")
            details += rows
            requests += len(rows)
            known |= {r["referenznummer"] for r in rows}
            # Cut by the budget or a 5xx: not complete, so the next run fetches the rest of today's Delta.
            track(delta_key, "delta", "aborted" if blocked else "complete" if _final(rows) == len(todo) else "partial",
                  fetched=len(rows))
            log.info("Delta: %s of %s new career-changer Jobs fetched (%s already had details)",
                     len(rows), len(todo), len(refnrs) - len(todo))

    # Pass 2: backfill the rest, Cells in plan order, until the budget runs out.
    if not blocked:
        used = len(details)
        try:
            p = plan(api, QC, keep_hard=True)
            cells = list(p.cells)
            for hard_params, n, facets in p.hard:
                cells += [c for _, c in _cover(api, hard_params)]
            requests += p.requests
            log.info("Backfill plan: %s Cells over %s Jobs", len(cells), p.root_count)
            for i, cell in enumerate(cells):
                if used >= budget:
                    log.info("Budget %s reached after %s details; %s Cells remain", budget, used, len(cells) - i)
                    break
                key = f"cell-{cell.cell_id}"
                if key in done_keys:
                    continue
                refnrs, page, blocked = _page_refnrs(api, cell, 1)
                requests += page
                if blocked:
                    track(key, "backfill", "aborted")
                    break
                # Skip what has details already. No offset resume: new Jobs shift a Cell's order between runs.
                todo = [r for r in dict.fromkeys(refnrs) if r not in known]
                room = budget - used
                rows, blocked = _detail_payload_rows(api, todo[:room], run_id, f"{run_id}-c{i:04d}", "backfill")
                details += rows
                used += len(rows)
                known |= {r["referenznummer"] for r in rows}
                if blocked:
                    track(key, "backfill", "aborted")
                    break
                # Complete only if every Job got a final answer within the budget; else the next run continues it.
                track(key, "backfill", "complete" if _final(rows) == len(todo) else "partial", fetched=len(rows))
        except ApiBlocked:
            blocked = True
            log.warning("BA blocked during the backfill plan; loaded %s rows", len(details))

    # Pass 3 (#166): all other Jobs from our own search dump, newest first, with what is left of the budget.
    if not blocked and len(details) < budget:
        todo = [r for r in _stock(destination, started_at) if r not in known]
        rows, blocked = _detail_payload_rows(api, todo[:budget - len(details)], run_id, f"{run_id}-stock", "stock")
        details += rows
        requests += len(rows)
        log.info("Stock: %s of %s active Jobs without details fetched", len(rows), len(todo))

    runs = [{"run_id": run_id, "started_at": started_at, "root_total": None, "slice": None,
             "catalog_version": None, "requests": requests, "status": "aborted" if blocked else "complete"}]
    info = load(destination, pipelines_dir, {"job_details": details, "detail_progress": progress_rows})
    if blocked:
        from .pipeline import RunAborted

        raise RunAborted(f"BA blocked run {run_id} after {requests} requests; loaded {len(details)} rows")
    more = daily_cap is not None and len(details) >= budget and today_count + len(details) < daily_cap
    return DetailsRun(info, more)
