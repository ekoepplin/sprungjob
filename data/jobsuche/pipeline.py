"""Delta run: plan the new Jobs of the last day into Cells, fetch every Cell, load the raw tables.

Raw contract: docs/sources/jobsuche.md §12. One run = one `pipeline.run()` = one load package.
"""

import datetime as dt
import hashlib
import json
import logging
import uuid
from typing import Any, Mapping

import dlt

from .api import JobsucheApi
from .planner import CAP, Cell, count, plan

log = logging.getLogger(__name__)

DELTA = {"veroeffentlichtseit": "1"}  # published today or yesterday
PAGE_SIZE = 500
PIPELINE_NAME = "jobsuche"
DATASET = "jobsuche_raw"
LAYOUT = "{table_name}/dt={YYYY}-{MM}-{DD}/{load_id}.{file_id}.{ext}"

COLUMNS = {
    "jobs": {"fetched_at": {"data_type": "timestamp"}, "entfernung": {"data_type": "bigint", "nullable": True}},
    "fetches": {"fetched_at": {"data_type": "timestamp"}, "complete": {"data_type": "bool"}},
    "runs": {"started_at": {"data_type": "timestamp"}, "slice": {"data_type": "bigint", "nullable": True}},
}


class FetchError(RuntimeError):
    pass


class _CountingApi:
    def __init__(self, api: JobsucheApi):
        self.api, self.requests = api, 0

    def search(self, params):
        self.requests += 1
        return self.api.search(params)


def filesystem_destination(bucket_url: str | None = None):
    """`bucket_url=None` lets dlt read it from config (`DESTINATION__FILESYSTEM__BUCKET_URL`)."""
    return dlt.destinations.filesystem(bucket_url=bucket_url, layout=LAYOUT)


def payload_and_hash(row: Mapping[str, Any]) -> tuple[str, str, Any]:
    """The search row as one JSON string (keys sorted), its sha256, and `entfernung` (query-dependent, kept out)."""
    row = dict(row)
    entfernung = row.pop("entfernung", None)
    payload = json.dumps(row, ensure_ascii=False, sort_keys=True)
    return payload, hashlib.sha256(payload.encode()).hexdigest(), entfernung


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def fetch_cell(api: JobsucheApi, cell: Cell, run_id: str, fetch_id: str, kind: str) -> tuple[list[dict], dict]:
    jobs, page, reported = [], 1, None
    while True:
        status, _, body = api.search({**cell.params, "size": PAGE_SIZE, "page": page})
        if status != 200:
            raise FetchError(f"HTTP {status} for Cell {dict(cell.params)} page {page}")
        fetched_at = _now()
        reported = body["maxErgebnisse"] if reported is None else reported
        rows = body.get("ergebnisliste") or []
        for position, row in enumerate(rows):
            payload, payload_hash, entfernung = payload_and_hash(row)
            jobs.append({"referenznummer": row["referenznummer"], "run_id": run_id, "fetch_id": fetch_id,
                         "page": page, "position": position, "fetched_at": fetched_at, "entfernung": entfernung,
                         "payload": payload, "payload_hash": payload_hash})
        if len(rows) < PAGE_SIZE or page * PAGE_SIZE >= min(reported, CAP):
            break
        page += 1
    unique = len({j["referenznummer"] for j in jobs})
    fetch = {"fetch_id": fetch_id, "run_id": run_id, "cell_id": cell.cell_id, "kind": kind,
             "params": json.dumps(dict(cell.params), ensure_ascii=False, sort_keys=True),
             "reported_count": reported, "fetched_rows": len(jobs), "unique_rows": unique,
             "complete": unique == reported, "fetched_at": _now()}
    return jobs, fetch


def run_delta(api: JobsucheApi, destination, pipelines_dir: str | None = None):
    """Plan and fetch the Delta, then load `jobs`, `fetches` and `runs` as one load package.

    Any planning or fetch error raises before `pipeline.run()`, so a failed run loads nothing.
    """
    api = _CountingApi(api)
    run_id, started_at = uuid.uuid4().hex, _now()
    root_total = count(api, {})["maxErgebnisse"]  # BA's total over all Jobs, for reconciliation downstream
    delta = plan(api, DELTA)
    log.info("Delta: %s Jobs in %s Cells (%s count requests)", delta.root_count, len(delta.cells), delta.requests)

    jobs, fetches = [], []
    for i, cell in enumerate(delta.cells):
        cell_jobs, fetch = fetch_cell(api, cell, run_id, f"{run_id}-{i:04d}", "delta")
        jobs += cell_jobs
        fetches.append(fetch)
    runs = [{"run_id": run_id, "started_at": started_at, "root_total": root_total, "slice": None,
             "requests": api.requests}]
    log.info("Fetched %s rows, %s unique Jobs of %s in the Delta, %s requests, %.0f s", len(jobs),
             len({j["referenznummer"] for j in jobs}), delta.root_count, api.requests,
             (_now() - started_at).total_seconds())

    resources = [dlt.resource(rows, name=name, write_disposition="append", columns=COLUMNS[name])
                 for name, rows in (("jobs", jobs), ("fetches", fetches), ("runs", runs))]
    pipeline = dlt.pipeline(pipeline_name=PIPELINE_NAME, destination=destination, dataset_name=DATASET,
                            pipelines_dir=pipelines_dir)
    return pipeline.run(dlt.source(lambda: resources, name=PIPELINE_NAME, max_table_nesting=0)(),
                        loader_file_format="parquet")
