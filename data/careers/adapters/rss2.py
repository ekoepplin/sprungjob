"""RSS 2.0 job feeds with the Google Base namespace, as SAP SuccessFactors RMK sites publish them
(DKB, BayernLB, LBBW, NordLB, NRW Bank, Volkswagen Group; verified live 2026-12-27).

GET {url} → <rss><channel><item><title/><link/><guid/><description/><g:employer/>…</item>…</rss>
One request returns the whole feed; there is no total, so `reported_total` = the items in the feed
(after `url_contains` filtering). The payload is the <item> as {tag: text}; Google Base tags keep
their `g:` prefix (g:employer, g:location, g:id, g:expiration_date, …). Country/brand filtering
happens in dbt (#159 decision), like rss_j2w.

`url_contains` (optional): keep only items whose <link> contains this substring — for brand subsets
inside a group feed (e.g. "/VWFS/" inside the Volkswagen Group feed).

params: url (required), url_contains (optional).
"""

import xml.etree.ElementTree as ET
from typing import Any, Mapping

from ..http import Http, checked_get
from . import Fetched, SchemaDrift, check_required

G = "{http://base.google.com/ns/1.0}"
REQUIRED = ["guid", "title", "link"]


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    try:
        root = ET.fromstring(checked_get(http, params["url"]))
    except ET.ParseError as e:
        raise SchemaDrift(f"feed is not XML: {e}") from e
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise SchemaDrift(f"expected <rss> with a <channel>, got <{root.tag}>")
    contains = params.get("url_contains")
    payloads = []
    for item in channel.findall("item"):
        payload = {}
        for child in item:
            tag = "g:" + child.tag[len(G):] if child.tag.startswith(G) else child.tag
            payload[tag] = (child.text or "").strip()
        if contains and contains not in payload.get("link", ""):
            continue
        payloads.append(payload)
    check_required(payloads, REQUIRED)
    postings = list({p["guid"]: p for p in payloads}.items())  # a repeated guid keeps the last
    return Fetched(postings, len(postings))
