"""Jobs2Web (SAP SuccessFactors Recruiting Marketing) XML job feed, e.g. adidas.

GET {url} → <source><job><title/><date/><referencenumber/><url/><company/><city/><country/>...</job>...</source>
One request returns the whole feed (worldwide); there is no total, so `reported_total` = jobs in the feed.
The payload is the <job> element as {tag: text}; country filtering happens in dbt (#159 decision).

params: url (required).
"""

import xml.etree.ElementTree as ET
from typing import Any, Mapping

from ..http import Http, checked_get
from . import Fetched, SchemaDrift, check_required

REQUIRED = ["referencenumber", "title", "country", "date", "url"]


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    try:
        root = ET.fromstring(checked_get(http, params["url"]))
    except ET.ParseError as e:
        raise SchemaDrift(f"feed is not XML: {e}") from e
    jobs = root.findall("job")
    if root.tag != "source" or not jobs:
        raise SchemaDrift(f"expected <source> with <job> elements, got <{root.tag}> with {len(jobs)} jobs")
    payloads = [{child.tag: (child.text or "").strip() for child in job} for job in jobs]
    check_required(payloads, REQUIRED)
    postings = list({p["referencenumber"]: p for p in payloads}.items())  # a repeated reference keeps the last
    return Fetched(postings, len(jobs))
