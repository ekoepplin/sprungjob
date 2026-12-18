"""Job details backfill (#141): one detail request per Job (`pc/v4/jobdetails`), budgeted and resumable.

Two passes per run, in this order:
- `new`: the Delta of career-changer Jobs (`quereinstieg=true` + `veroeffentlichtseit=1`), at most once per UTC day;
- `backfill`: the remaining career-changer Jobs, Cells planned like the Catalog but scoped to `quereinstieg=true`.

The payload is stored unchanged (owner decision 2026-12-18: no masking in the first iteration; the PII fields are
identified in the data contract, masking is a later iteration). Progress is the raw tables themselves:
`detail_progress` marks completed units (a Delta day, a Cell), `job_details` holds one row per fetched Job.
A block (ApiBlocked) loads what was fetched, writes `detail_progress.status = aborted`, and raises RunAborted.
"""

import datetime as dt
import logging
import uuid
from typing import Any

import dlt

from .api import ApiBlocked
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
        except ApiBlocked:
            blocked = True
            break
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


def run_details(api, destination, budget: int, pipelines_dir: str | None = None):
    """Fetch up to `budget` details (Delta first, then backfill), load `job_details` + `detail_progress`."""
    run_id, started_at = uuid.uuid4().hex, dt.datetime.now(dt.timezone.utc)
    today = dt.datetime.now(dt.timezone.utc).date()

    progress = _completed(destination, "detail_progress")
    done_keys = {p["key"] for p in progress if p["status"] == "complete"}
    # A partial Cell resumes after the refnrs it already fetched; an aborted Delta day counts as done
    # (the block rule), like the daily run's slice logic.
    fetched_before = {p["key"]: p["fetched"] for p in progress if p["status"] == "partial"}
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
            rows, blocked = _detail_payload_rows(api, refnrs, run_id, f"{run_id}-delta", "new")
            details += rows
            requests += len(rows)
            track(delta_key, "delta", "aborted" if blocked else "complete")
            log.info("Delta: %s of %s career-changer Jobs fetched", len(rows), len(refnrs))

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
                refnrs = refnrs[fetched_before.get(key, 0):]  # resume a partial Cell after what it fetched
                if blocked:
                    track(key, "backfill", "aborted")
                    break
                room = budget - used
                rows, blocked = _detail_payload_rows(api, refnrs[:room], run_id, f"{run_id}-c{i:04d}", "backfill")
                details += rows
                used += len(rows)
                if blocked:
                    track(key, "backfill", "aborted")
                    break
                # A Cell is complete only if all of it fits the budget; otherwise it resumes next run.
                track(key, "backfill", "complete" if len(rows) == len(refnrs) else "partial",
                      fetched=len(rows) + fetched_before.get(key, 0))
        except ApiBlocked:
            blocked = True
            log.warning("BA blocked during the backfill plan; loaded %s rows", len(details))

    runs = [{"run_id": run_id, "started_at": started_at, "root_total": None, "slice": None,
             "catalog_version": None, "requests": requests, "status": "aborted" if blocked else "complete"}]
    info = load(destination, pipelines_dir, {"job_details": details, "detail_progress": progress_rows})
    if blocked:
        from .pipeline import RunAborted

        raise RunAborted(f"BA blocked run {run_id} after {requests} requests; loaded {len(details)} rows")
    return info
