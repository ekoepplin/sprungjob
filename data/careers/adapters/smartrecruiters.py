"""SmartRecruiters public Posting API (no auth): list postings, then one detail request per posting.

List:   GET https://api.smartrecruiters.com/v1/companies/{company_id}/postings?country=..&limit=100&offset=..
Detail: GET .../postings/{id} — the list has no description; the detail adds `jobAd.sections` (description,
qualifications, ...). The detail response is a superset of the list item, so it is the payload.

params: company_id (required), country (optional ISO-2, filters at the source).
"""

import json
from typing import Any, Mapping

from ..http import Http, checked_get, raise_for
from . import Fetched, check_required

BASE = "https://api.smartrecruiters.com/v1/companies/{company_id}/postings"
PAGE = 100
# Structure, not content: an empty description is a fill-rate question for dbt (2026-12-21: 1 of 264 SAP postings
# has its text only in `additionalInformation`), a missing `jobAd.sections` means the API changed.
REQUIRED = ["id", "name", "location.country", "releasedDate", "jobAd.sections"]


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    url = BASE.format(company_id=params["company_id"])
    query = {"limit": PAGE}
    if params.get("country"):
        query["country"] = params["country"]
    ids, total, offset = [], None, 0
    while True:
        body = json.loads(checked_get(http, url, {**query, "offset": offset}))
        total = body["totalFound"]
        content = body.get("content") or []
        ids += [item["id"] for item in content]
        offset += len(content)
        if not content or offset >= total:
            break
    postings = []
    for i in dict.fromkeys(ids):
        status, _, raw = http.get(f"{url}/{i}")
        if status == 404:  # closed between list and detail: not fetched, so this snapshot is incomplete
            continue
        raise_for(status, f"{url}/{i}")
        postings.append((str(i), json.loads(raw)))
    check_required((p for _, p in postings), REQUIRED)
    return Fetched(postings, total)
