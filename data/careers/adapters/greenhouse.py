"""Greenhouse job boards via the public Boards API (no auth; N26, Trade Republic, verified 2026-12-27).

List:   GET https://boards-api.greenhouse.io/v1/boards/{board}/jobs → {"jobs": [...], "meta": {"total": n}}
Detail: GET .../jobs/{id} — the list item has no description; the detail adds `content` (HTML) and is
a superset, so the detail response is the payload (same decision as workday/smartrecruiters).

params: board (required) — the board name in the API path, which is not always the company slug
(Trade Republic: `traderepublic`, the obvious name, is an empty board; its jobs are on `traderepublicbank`).
"""

import json
from typing import Any, Mapping

from ..http import Http, checked_get, raise_for
from . import Fetched, SchemaDrift, check_required

BASE = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
REQUIRED = ["id", "title", "content"]


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    base = BASE.format(board=params["board"])
    body = json.loads(checked_get(http, base))
    jobs = body.get("jobs")
    if not isinstance(jobs, list):
        raise SchemaDrift("list answer has no jobs")
    total = (body.get("meta") or {}).get("total", body.get("total"))
    postings = []
    for job in jobs:
        job_id = job.get("id")
        if job_id is None:
            raise SchemaDrift("a list item has no id")
        status, _, raw = http.get(f"{base}/{job_id}")
        if status == 404:  # closed between list and detail: not fetched, so this snapshot is incomplete
            continue
        raise_for(status, f"{base}/{job_id}")
        detail = json.loads(raw)
        postings.append((str(detail["id"]), detail))
    check_required([p for _, p in postings], REQUIRED)
    return Fetched(postings, total)
