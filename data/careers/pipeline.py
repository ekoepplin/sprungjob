"""Careers run: fetch every enabled source in the registry, load one snapshot per source (#159).

Raw contract: contracts/careers_raw.odcs.yaml. One run = one `pipeline.run()` = one load package, append-only.
Each source is isolated: a failing source gets a `source_runs` row with its status and loads no postings; the
others still load. A posting that is missing from the next *complete* snapshot of its source has closed —
that is derived in dbt, not here (the filesystem destination cannot merge without Delta/Iceberg).
"""

import datetime as dt
import hashlib
import json
import logging
import uuid
from typing import Any, Callable, Mapping

import dlt

from jobsuche.pipeline import LAYOUT

from .adapters import Fetched, SchemaDrift, adapters
from .http import Blocked, Http
from .registry import Source

log = logging.getLogger(__name__)

PIPELINE_NAME = "careers"
DATASET = "careers_raw"

COLUMNS = {
    "postings": {"source_id": {"data_type": "text"}, "company": {"data_type": "text"},
                 "ats": {"data_type": "text"}, "native_id": {"data_type": "text"},
                 "run_id": {"data_type": "text"}, "fetched_at": {"data_type": "timestamp"},
                 "payload": {"data_type": "text"}, "payload_hash": {"data_type": "text"}},
    "source_runs": {"source_id": {"data_type": "text"}, "run_id": {"data_type": "text"},
                    "started_at": {"data_type": "timestamp"}, "finished_at": {"data_type": "timestamp"},
                    "ats": {"data_type": "text"}, "params": {"data_type": "text"},
                    "status": {"data_type": "text"}, "fetched": {"data_type": "bigint"},
                    "reported_total": {"data_type": "bigint", "nullable": True},
                    "complete": {"data_type": "bool"}, "error": {"data_type": "text", "nullable": True}},
    "runs": {"run_id": {"data_type": "text"}, "started_at": {"data_type": "timestamp"},
             "sources_ok": {"data_type": "bigint"}, "sources_failed": {"data_type": "bigint"},
             "status": {"data_type": "text"}},
}


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def filesystem_destination(bucket_url: str | None = None):
    """`bucket_url=None` lets dlt read it from config (`DESTINATION__FILESYSTEM__BUCKET_URL`)."""
    return dlt.destinations.filesystem(bucket_url=bucket_url, layout=LAYOUT)


def payload_and_hash(payload: Mapping[str, Any]) -> tuple[str, str]:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return text, hashlib.sha256(text.encode()).hexdigest()


def fetch_source(http: Http, source: Source, run_id: str,
                 registry: Mapping[str, Callable[[Http, Mapping[str, Any]], Fetched]]) -> tuple[list[dict], dict]:
    """Postings and the `source_runs` row for one source; never raises for a source-level failure."""
    started_at, postings, fetched = _now(), [], None
    status, error = "ok", None
    try:
        fetched = registry[source.ats](http, source.params)
    except Blocked as e:
        status, error = "blocked", str(e)
    except SchemaDrift as e:
        status, error = "schema_drift", str(e)
    except Exception as e:  # noqa: BLE001 — one broken site must not stop the others
        status, error = "failed", f"{type(e).__name__}: {e}"
    if fetched is not None:
        fetched_at = _now()
        for native_id, payload in fetched.postings:
            text, digest = payload_and_hash(payload)
            postings.append({"source_id": source.id, "company": source.company, "ats": source.ats,
                             "native_id": native_id, "run_id": run_id, "fetched_at": fetched_at,
                             "payload": text, "payload_hash": digest})
    reported = fetched.reported_total if fetched else None
    row = {"source_id": source.id, "run_id": run_id, "started_at": started_at, "finished_at": _now(),
           "ats": source.ats, "params": json.dumps(source.params, sort_keys=True), "status": status,
           "fetched": len(postings), "reported_total": reported,
           "complete": status == "ok" and reported is not None and len(postings) == reported, "error": error}
    log.info("%s: %s, %s postings (reported %s)%s", source.id, status, len(postings), reported,
             f" — {error}" if error else "")
    return postings, row


def load(destination, pipelines_dir: str | None, tables: dict[str, list[dict]]):
    resources = [dlt.resource(rows, name=name, write_disposition="append", columns=COLUMNS[name])
                 for name, rows in tables.items() if rows]
    pipeline = dlt.pipeline(pipeline_name=PIPELINE_NAME, destination=destination, dataset_name=DATASET,
                            pipelines_dir=pipelines_dir)
    return pipeline.run(dlt.source(lambda: resources, name=PIPELINE_NAME, max_table_nesting=0)(),
                        loader_file_format="parquet")


def run_careers(http: Http, sources: list[Source], destination, pipelines_dir: str | None = None,
                only: set[str] | None = None) -> dict:
    """Fetch every enabled source (or the ids in `only`), load one package. Returns a summary dict."""
    run_id, started_at, registry = uuid.uuid4().hex, _now(), adapters()
    selected = [s for s in sources if (s.id in only if only else s.enabled)]
    postings, source_runs = [], []
    for source in selected:
        rows, row = fetch_source(http, source, run_id, registry)
        postings += rows
        source_runs.append(row)
    failed = [r["source_id"] for r in source_runs if r["status"] != "ok"]
    runs = [{"run_id": run_id, "started_at": started_at, "sources_ok": len(source_runs) - len(failed),
             "sources_failed": len(failed), "status": "complete" if not failed else "partial"}]
    load(destination, pipelines_dir, {"postings": postings, "source_runs": source_runs, "runs": runs})
    return {"run_id": run_id, "postings": len(postings), "sources": len(source_runs), "failed": failed}
