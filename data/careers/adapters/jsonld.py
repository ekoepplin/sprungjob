"""Detail pages with a JSON-LD `JobPosting`, enumerated via sitemap or a rendered listing page.

Sites (verified live 2026-12-27): Commerzbank and KfW publish every job as a detail URL in their
sitemap.xml; ING (Radancy) and HVB (Taleo) render their listing pages server-side with detail links.
Each detail page carries one or more `<script type="application/ld+json">` blocks; the `JobPosting`
one (object or list) is the payload, plus `source_url`. The native id is the `id=` query parameter or
the trailing number of the detail URL.

params:
  sitemap: URL of a sitemap.xml (mode 1). `url_contains` (optional) filters the <loc> entries.
  listing: URL template of a listing page with a `{page}` placeholder (mode 2), `detail_contains`
           (required): substring a detail href must contain. Pages are fetched from `page_start`
           (default 1) in steps of `page_step` (default 1), stopping when a page adds no new detail
           link or `max_pages` (default 60) is reached. HVB counts in offsets: page_start 0,
           page_step 15; ING counts in page numbers: defaults.
  country: ISO code (optional). Keeps a posting only if one of its `jobLocation` addresses has this
           `addressCountry`, for global boards without a country facet (Commerzbank: 268 DE of 356,
           the rest BG/CZ/PL/LU…, measured 2026-12-27). The country is only known after the detail
           fetch, so `reported_total` drops by the postings filtered out; a posting without any
           `addressCountry` is `SchemaDrift` (it could not be filtered).
"""

import html
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any, Mapping

from ..http import Http, HttpError, checked_get, raise_for
from . import Fetched, SchemaDrift, check_required

LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
LINK = re.compile(r'href="([^"]+)"')
DEFAULT_MAX_PAGES = 60
REQUIRED = ["title"]


def _native_id(url: str) -> str:
    m = re.search(r"[?&]id=(\d+)", url) or re.search(r"/(\d+)/?$", url)
    return m.group(1) if m else url


def _job_postings(html: str) -> list[dict]:
    postings = []
    for block in LD.findall(html):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                postings.append(item)
    return postings


def _countries(posting: Mapping[str, Any]) -> set[str]:
    locations = posting.get("jobLocation")
    locations = locations if isinstance(locations, list) else [locations]
    return {str(loc["address"]["addressCountry"]).upper() for loc in locations
            if isinstance(loc, Mapping) and isinstance(loc.get("address"), Mapping)
            and loc["address"].get("addressCountry")}


def _detail_urls(http: Http, params: Mapping[str, Any]) -> tuple[list[str], int | None]:
    """Mode 1: every sitemap <loc> (filtered), total = that count. Mode 2: listing pages paged until
    no new detail link appears. Returns (urls in order, reported_total or None)."""
    if "sitemap" in params:
        xml = checked_get(http, params["sitemap"])
        try:
            root = ET.fromstring(xml)
        except ET.ParseError as e:
            raise SchemaDrift(f"sitemap is not XML: {e}") from e
        urls = [html.unescape(el.text or "").strip() for el in root.iter() if el.tag.endswith("loc")]
        if params.get("url_contains"):
            urls = [u for u in urls if params["url_contains"] in u]
        return list(dict.fromkeys(urls)), len(urls)
    template, contains = params["listing"], params["detail_contains"]
    urls, pages_left = [], int(params.get("max_pages", DEFAULT_MAX_PAGES))
    page, step = int(params.get("page_start", 1)), int(params.get("page_step", 1))
    while pages_left > 0:
        page_html = checked_get(http, template.replace("{page}", str(page))).decode("utf-8", "replace")
        found = [urllib.parse.urljoin(template.replace("{page}", "1"), h) for h in LINK.findall(page_html)
                 if contains in h]
        new = [u for u in dict.fromkeys(found) if u not in set(urls)]
        if not new:
            break
        urls += new
        page += step
        pages_left -= 1
    return urls, None


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    if "sitemap" not in params and "listing" not in params:
        raise SchemaDrift("params need either sitemap or listing")
    urls, reported = _detail_urls(http, params)
    postings, outside = [], 0
    country = str(params["country"]).upper() if params.get("country") else None
    for url in urls:
        status, _, raw = http.get(url)
        if status == 404:  # closed between listing and detail: not fetched, so this snapshot is incomplete
            continue
        raise_for(status, url)
        page_html = raw.decode("utf-8", "replace")
        for posting in _job_postings(page_html):
            if country:
                countries = _countries(posting)
                if not countries:
                    raise SchemaDrift(f"no jobLocation addressCountry to filter on: {url}")
                if country not in countries:
                    outside += 1
                    continue
            posting = dict(posting, source_url=url)
            postings.append((_native_id(url), posting))
    check_required([p for _, p in postings], REQUIRED)
    return Fetched(postings, reported - outside if reported is not None else None)
