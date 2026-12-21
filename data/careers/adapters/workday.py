"""Workday career sites via the CXS JSON API that the site's own frontend calls (no auth).

List:   POST https://{host}/wday/cxs/{tenant}/{site}/jobs  {"appliedFacets": {...}, "limit": 20, "offset": n}
Detail: GET  https://{host}/wday/cxs/{tenant}/{site}{externalPath} → `jobPostingInfo` (description, country, ...).
The list carries no description, so the detail response is the payload.

Quirks (observed 2026-12-21 on Airbus, Heidelberg Materials):
- `total` is only filled on offset 0; later pages say 0. Read it once, page until a short page.
- The country facet id differs per tenant, and so may the value labels: both sites below list "Deutschland",
  an English tenant would say "Germany". `country` is given by name and resolved to the tenant's
  `locationCountry` facet id from the first (unfiltered) answer; the facet may be nested (e.g. under
  `locationMainGroup`).
- `limit` above 20 is rejected by some tenants; 20 is what the frontend uses.
- Workday fronts every request with a Cloudflare challenge. A bare urllib client gets 429
  `cf-mitigated: challenge` even at 1 request per 1.5 s; the headers the career-site frontend sends with
  its own calls (browser User-Agent, `Origin`/`Referer`/`Sec-Fetch-*`) pass. Set per request because the
  shared client's honest bot User-Agent stays for every other ATS.

params: host, tenant, site (required), country (optional, facet name as the site shows it).
"""

import json
from typing import Any, Mapping

from ..http import Http, checked_post_json, raise_for
from . import Fetched, SchemaDrift, check_required

PAGE = 20
REQUIRED = ["jobPostingInfo.id", "jobPostingInfo.title", "jobPostingInfo.jobReqId", "jobPostingInfo.startDate",
            "jobPostingInfo.jobDescription"]
BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko)"
                         " Chrome/131.0.0.0 Safari/537.36",
           "Accept-Language": "de-DE,de;q=0.9,en;q=0.8"}


def _headers(origin: str, page: str) -> dict:
    return {**BROWSER, "Origin": origin, "Referer": page, "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": "empty"}


def _country_facet(facets, country):
    """Id of `country` in the (possibly nested) `locationCountry` facet, else None."""
    for facet in facets:
        values = facet.get("values") or []
        if facet.get("facetParameter") == "locationCountry":
            return next((v["id"] for v in values if v.get("descriptor") == country), None)
        nested = [v for v in values if "facetParameter" in v]
        if nested and (found := _country_facet(nested, country)):
            return found
    return None


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    base = f"https://{params['host']}/wday/cxs/{params['tenant']}/{params['site']}"
    origin = f"https://{params['host']}/"
    list_headers = _headers(origin, f"{origin}en-US/{params['site']}/search")
    facets: dict[str, list[str]] = {}
    if params.get("country"):
        first = json.loads(checked_post_json(http, f"{base}/jobs", {"appliedFacets": {}, "limit": 1, "offset": 0,
                                                                     "searchText": ""},
                                            referer=f"{origin}en-US/{params['site']}/search",
                                            headers=list_headers))
        facet_id = _country_facet(first.get("facets") or [], params["country"])
        if facet_id is None:
            raise SchemaDrift(f"no locationCountry facet value {params['country']!r}")
        facets = {"locationCountry": [facet_id]}
    paths, total, offset = [], None, 0
    while True:
        body = json.loads(checked_post_json(http, f"{base}/jobs", {"appliedFacets": facets, "limit": PAGE,
                                                                    "offset": offset, "searchText": ""},
                                            referer=f"{origin}en-US/{params['site']}/search",
                                            headers=list_headers))
        if "jobPostings" not in body:
            raise SchemaDrift("list answer has no jobPostings")
        if offset == 0:
            total = body.get("total")
        page = body["jobPostings"]
        paths += [p["externalPath"] for p in page if p.get("externalPath")]
        offset += len(page)
        if len(page) < PAGE or (total is not None and offset >= total):
            break
    postings = []
    for path in dict.fromkeys(paths):
        status, _, raw = http.get(f"{base}{path}",
                                  headers=_headers(origin, f"{origin}en-US/{params['site']}{path}"))
        if status == 404:  # closed between list and detail: not fetched, so this snapshot is incomplete
            continue
        raise_for(status, f"{base}{path}")
        payload = json.loads(raw)
        payload["externalPath"] = path  # the stable URL part; jobPostingInfo.externalUrl is site-specific
        postings.append(payload)
    check_required(postings, REQUIRED)
    return Fetched([(p["jobPostingInfo"]["id"], p) for p in postings], total)  # posting id: a req can have several postings
