"""ESCO run: crawl one ESCO version and load it to `esco_raw` (#184).

Raw contract: contracts/esco_raw.odcs.yaml. `labels` repeats the German labels one row per label (preferred,
alt, hidden), so SQL never has to unnest JSON arrays. One run = one load package, append-only; each row carries
`version` and `run_id`, so dbt picks the pinned version's latest complete run. An incomplete crawl
(skill count != the API's total) loads only its `runs` row, so a partial vocabulary never lands.
ESCO is reused under the European Commission reuse notice (Decision 2011/833/EU); attribution in
transformations/SKILLS.md.
"""

import datetime as dt
import json
import logging
import uuid

import dlt

from jobsuche.pipeline import LAYOUT

from .api import Api
from .crawl import crawl

log = logging.getLogger(__name__)

PIPELINE_NAME = "esco"
DATASET = "esco_raw"



def _cols(spec: str) -> dict[str, dict]:
    """"name:type[?]" pairs → dlt column hints; `?` = nullable. Fresh dicts: dlt mutates hints."""
    out = {}
    for item in spec.split():
        name, kind = item.split(":")
        out[name] = {"data_type": kind.rstrip("?"), **({"nullable": True} if kind.endswith("?") else {})}
    return out


COLUMNS = {
    "skills": _cols("version:text uri:text preferred_label_de:text? alt_labels_de:text hidden_labels_de:text "
                    "description_de:text? skill_type:text? reuse_level:text? broader_uris:text status:text? "
                    "run_id:text fetched_at:timestamp"),
    "labels": _cols("version:text uri:text label_de:text label_type:text run_id:text fetched_at:timestamp"),
    "concepts": _cols("version:text uri:text preferred_label_de:text? code:text? broader_uris:text "
                      "run_id:text fetched_at:timestamp"),
    "runs": _cols("run_id:text version:text started_at:timestamp finished_at:timestamp requests:bigint "
                  "skills:bigint concepts:bigint reported_total:bigint? status:text"),
}


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def _labels(skill: dict) -> list[tuple[str, str]]:
    """(label, preferred|alt|hidden) per skill, each label once (first type wins), blanks dropped."""
    seen, out = set(), []
    for kind, values in (("preferred", [skill["label"]]), ("alt", skill["alt"]), ("hidden", skill["hidden"])):
        for label in values:
            label = (label or "").strip()
            if label and label not in seen:
                seen.add(label)
                out.append((label, kind))
    return out


def filesystem_destination(bucket_url: str | None = None):
    """`bucket_url=None` lets dlt read it from config (`DESTINATION__FILESYSTEM__BUCKET_URL`)."""
    return dlt.destinations.filesystem(bucket_url=bucket_url, layout=LAYOUT)


def run_esco(api: Api, version: str, destination, pipelines_dir: str | None = None) -> dict:
    run_id, started_at = uuid.uuid4().hex, _now()
    result = crawl(api, version)
    fetched_at = _now()
    status = "complete" if result.complete else "incomplete"
    skills = labels = concepts = []
    if result.complete:
        labels = [{"version": version, "uri": s["uri"], "label_de": label, "label_type": kind, "run_id": run_id,
                   "fetched_at": fetched_at} for s in result.skills.values() for label, kind in _labels(s)]
        skills = [{"version": version, "uri": s["uri"], "preferred_label_de": s["label"],
                   "alt_labels_de": _json(s["alt"]), "hidden_labels_de": _json(s["hidden"]),
                   "description_de": s["desc"], "skill_type": s["type"], "reuse_level": s["reuse"],
                   "broader_uris": _json(s["broader"]), "status": s["status"], "run_id": run_id,
                   "fetched_at": fetched_at} for s in result.skills.values()]
        concepts = [{"version": version, "uri": c["uri"], "preferred_label_de": c["label"], "code": c["code"],
                     "broader_uris": _json(c["broader"]), "run_id": run_id, "fetched_at": fetched_at}
                    for c in result.concepts.values()]
    runs = [{"run_id": run_id, "version": version, "started_at": started_at, "finished_at": _now(),
             "requests": result.requests, "skills": len(result.skills), "concepts": len(result.concepts),
             "reported_total": result.reported_total, "status": status}]
    log.info("ESCO %s: %s, %s skills (API total %s), %s concepts, %s requests", version, status,
             len(result.skills), result.reported_total, len(result.concepts), result.requests)
    tables = {"skills": skills, "labels": labels, "concepts": concepts, "runs": runs}
    resources = [dlt.resource(rows, name=name, write_disposition="append", columns=COLUMNS[name])
                 for name, rows in tables.items() if rows]
    pipeline = dlt.pipeline(pipeline_name=PIPELINE_NAME, destination=destination, dataset_name=DATASET,
                            pipelines_dir=pipelines_dir)
    pipeline.run(dlt.source(lambda: resources, name=PIPELINE_NAME, max_table_nesting=0)(),
                 loader_file_format="parquet")
    return {"run_id": run_id, "version": version, "status": status, "skills": len(result.skills),
            "reported_total": result.reported_total, "concepts": len(result.concepts),
            "requests": result.requests}
