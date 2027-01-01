"""DZ Bank career job-search JSON API (endpoint found in the karriere.dzbank.de page source,
verified live 2027-01-01).

GET https://api-portal.dzbank.de/jobsearch/jobs → a flat JSON array, ALL jobs in one response
(no paging: `?page=N` returns the same list). Every item carries the full HTML description;
the SuccessFactors detail link behind `joblink` is not fetched.

params: none.

Unofficial endpoint like the BA Jobsuche API (ADR 0001): no contract, no SLA. Keep the volume
at one request per run and watch for schema drift (REQUIRED below).
"""

import json
from typing import Any, Mapping

from ..http import Http, checked_get
from . import Fetched, SchemaDrift, check_required

BASE = "https://api-portal.dzbank.de/jobsearch/jobs"
REQUIRED = ["jobReqId", "stellenbezeichnung", "standort"]


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    body = json.loads(checked_get(http, BASE))
    if not isinstance(body, list):
        raise SchemaDrift(f"expected a JSON array of jobs, got {type(body).__name__}")
    check_required(body, REQUIRED)
    return Fetched([(str(r["jobReqId"]), r) for r in body], len(body))