"""Bank adapters (#182/#201): parsing of recorded/representative responses, pagination, isolation.

Fixtures are trimmed real responses (recorded 2026-12-27) or structurally identical stand-ins.
"""

import json
from pathlib import Path

import pytest

from careers.adapters import SchemaDrift, beesite, dzbank, greenhouse, helaba, jsonld, rss2, sparkasse
from careers.http import Blocked
from careers.registry import Source, load_sources

# --- recorded/representative responses -------------------------------------------------------------------------

DKB_RSS = """<?xml version="1.0" encoding="UTF-8" ?><rss version="2.0" xmlns:g="http://base.google.com/ns/1.0">
<channel><title></title><description></description><language>de_DE</language><ttl>720</ttl>
<item><title>Finanzierungsberater (m/w/d) (Berlin, BE, DE)</title><description><![CDATA[<p>Text</p>]]></description>
<link>https://jobs.dkb.de/job/Berlin-Finanzierungsberater/982566201/</link><guid>982566201</guid>
<g:id>982566201</g:id><g:employer>DKB Das kann Bank</g:employer><g:location>Berlin, BE, DE</g:location></item>
<item><title>Zweiter Job (Muenchen)</title><description><![CDATA[<p>Text 2</p>]]></description>
<link>https://jobs.dkb.de/job/Muenchen-Zweiter/982566202/</link><guid>982566202</guid>
<g:employer>DKB Das kann Bank</g:employer><g:location>Muenchen, BY, DE</g:location></item>
</channel></rss>""".encode()

VW_RSS = DKB_RSS.replace(b"https://jobs.dkb.de/job/Berlin-Finanzierungsberater/982566201/",
                         b"https://jobs.volkswagen-group.com/VWFS/job/Berlin-X/1/") \
               .replace(b"https://jobs.dkb.de/job/Muenchen-Zweiter/982566202/",
                         b"https://jobs.volkswagen-group.com/Volkswagen/job/Wolfsburg-Y/2/")

GH_LIST = {"jobs": [{"id": "8473123"}, {"id": "8473124"}], "meta": {"total": 2}}
GH_DETAILS = {"8473123": {"id": "8473123", "title": "AFC Analyst", "content": "<p>Desc</p>"},
              "8473124": {"id": "8473124", "title": "Android Engineer", "content": "<p>Desc 2</p>"}}

SPK_ITEMS = [{"id": "225216", "title": "Berater A"}, {"id": "225217", "title": "Berater B"},
             {"id": "230849", "title": "Berater C"}]

BEESITE_ITEMS = [{"MatchedObjectId": "61958", "MatchedObjectDescriptor": {"PositionID": "61958",
                                                                           "PositionTitle": "Senior Engineer"}},
                 {"MatchedObjectId": "63117", "MatchedObjectDescriptor": {"PositionID": "63117",
                                                                          "PositionTitle": "Product Manager"}}]

HELABA_PAGES = {0: {"total": 3, "page": 0, "per_page": 2,
                    "results": [{"nid": 4631, "title": "SAP Betreuung", "url": "/de/karriere/jobs/a",
                                 "location": "Offenbach"},
                                {"nid": 4632, "title": "Cash Management", "url": "/de/karriere/jobs/b"}]},
                1: {"total": 3, "page": 1, "per_page": 2,
                    "results": [{"nid": 4633, "title": "IT Security", "url": "/de/karriere/jobs/c"}]}}

DZ_JOBS = [{"jobReqId": "8199", "funktionsgebiet": "Recht, Compliance und Revision",
            "standort": "Düsseldorf, DE",
            "stellenbezeichnung": "Rechtsreferendariat (m/w/d)",
            "beschreibung": "<p>Volle Stellenbeschreibung</p>",
            "karrierelevel": "Praktikum", "publiziert": "19.10.2026",
            "joblink": "https://career5.successfactors.eu/career?career_job_req_id=8199"},
           {"jobReqId": "8200", "funktionsgebiet": "Zentralbereich",
            "standort": "Frankfurt am Main, DE", "stellenbezeichnung": "Risk Analyst",
            "beschreibung": "<p>Text 2</p>", "karrierelevel": "Berufserfahren",
            "publiziert": "02.12.2026",
            "joblink": "https://career5.successfactors.eu/career?career_job_req_id=8200"}]

CB_SITEMAP = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="https://www.sitemaps.org/schemas/schemas/0.9">
<url><loc>https://jobs.commerzbank.com/index.php?ac=jobad&amp;id=61589</loc></url>
<url><loc>https://jobs.commerzbank.com/index.php?ac=jobad&amp;id=61674</loc></url>
<url><loc>https://jobs.commerzbank.com/index.php?ac=contact</loc></url>
</urlset>"""
CB_DETAILS = {"https://jobs.commerzbank.com/index.php?ac=jobad&id=61589":
              '<html><head><script type="application/ld+json">{"@type": "JobPosting", "title": "SAP Support", '
              '"datePosted": "2026-07-08"}</script></head><body></body></html>',
              "https://jobs.commerzbank.com/index.php?ac=jobad&id=61674": None}  # 404: closed in between

ING_LIST = ('<html><body><a href="/de/stellenbeschreibung/brussel/senior-cje/3121/48092888640">Job</a>'
            '<a href="/de/stellenbeschreibung/frankfurt/pm/3121/47873531008">Job 2</a></body></html>')
ING_DETAIL = {'https://careers.ing.com/de/stellenbeschreibung/brussel/senior-cje/3121/48092888640':
              '<html><script type="application/ld+json">{"@type": "JobPosting", '
              '"title": "Senior CJE", "datePosted": "2026-12-26"}</script></html>',
              "https://careers.ing.com/de/stellenbeschreibung/frankfurt/pm/3121/47873531008":
              '<html><script type="application/ld+json">[{"@type": "WebPage", "x": 1}, {"@type": "JobPosting", '
              '"title": "PM Frankfurt"}]</script></html>'}


class FakeHttp:
    """Serves the fixtures above; unknown URLs answer 404."""

    def __init__(self):
        self.calls = []

    def get(self, url, params=None, headers=None):
        self.calls.append((url, dict(params or {})))
        if url == "https://jobs.dkb.de/rss.xml":
            return 200, {}, DKB_RSS
        if url == "https://jobs.volkswagen-group.com/rss.xml":
            return 200, {}, VW_RSS
        if url == "https://boards-api.greenhouse.io/v1/boards/n26/jobs":
            return 200, {}, json.dumps(GH_LIST).encode()
        if url.startswith("https://boards-api.greenhouse.io/v1/boards/n26/jobs/"):
            detail = GH_DETAILS.get(url.rsplit("/", 1)[1])
            return (200, {}, json.dumps(detail).encode()) if detail else (404, {}, b"")
        if url == "https://www.sparkasse.de/api/job-market/jobs/search":
            offset, limit = int((params or {}).get("offset", 0)), int((params or {}).get("limit", 100))
            return 200, {}, json.dumps({"jobs": {"count": 3, "items": SPK_ITEMS[offset:offset + limit]}}).encode()
        if url.startswith("https://api-deutschebank.beesite.de/lookup/country/"):
            return 200, {}, json.dumps({"lookup": {"tablename": "country",
                                                   "items": [{"id": 46, "label": "Deutschland"},
                                                             {"id": 5, "label": "Indien"}]}}).encode()
        if url.startswith("https://api-deutschebank.beesite.de/search/"):
            import urllib.parse as _p
            criteria = json.loads(_p.unquote(url.split("?data=")[1])).get("SearchCriteria")
            if criteria and criteria[0]["CriterionValue"] == "46":  # Deutschland-Filter wirkt
                items, count = BEESITE_ITEMS[:1], 1
            else:
                items, count = BEESITE_ITEMS, 2
            return 200, {}, json.dumps({"SearchResult": {"SearchResultCountAll": count,
                                                         "SearchResultItems": items}}).encode()
        if url == "https://www.helaba.com/de/karriere/jobs/api/results":
            page = HELABA_PAGES.get(int((params or {}).get("page", -1)))
            return (200, {}, json.dumps(page).encode()) if page else (404, {}, b"")
        if url == "https://api-portal.dzbank.de/jobsearch/jobs":
            return 200, {}, json.dumps(DZ_JOBS).encode()
        if url == "https://jobs.commerzbank.com/sitemap.xml":
            return 200, {}, CB_SITEMAP
        if url in CB_DETAILS:
            body = CB_DETAILS[url]
            return (200, {}, body.encode()) if body else (404, {}, b"")
        if url.startswith("https://careers.ing.com/de/jobsuche?"):
            return 200, {}, ING_LIST.encode()  # every page repeats the same two links: pagination stops
        if url in ING_DETAIL:
            return 200, {}, ING_DETAIL[url].encode()
        if url == "https://blocked.example/rss.xml":
            return 429, {}, b""
        return 404, {}, b""

    def post_json(self, url, body, referer=None, headers=None):
        return self.get(url, body, headers)


# --- rss2 ---------------------------------------------------------------------------------------------------------

def test_rss2_parses_google_base_fields():
    fetched = rss2.fetch(FakeHttp(), {"url": "https://jobs.dkb.de/rss.xml"})
    assert fetched.reported_total == 2 and len(fetched.postings) == 2
    native_id, payload = fetched.postings[0]
    assert native_id == "982566201" and payload["g:employer"] == "DKB Das kann Bank"
    assert set(rss2.REQUIRED) <= set(payload)


def test_rss2_url_contains_filters_brand_subset():
    fetched = rss2.fetch(FakeHttp(), {"url": "https://jobs.volkswagen-group.com/rss.xml",
                                      "url_contains": "/VWFS/"})
    assert len(fetched.postings) == 1 and "/VWFS/" in fetched.postings[0][1]["link"]


def test_rss2_html_is_schema_drift():
    class Html(FakeHttp):
        def get(self, url, params=None, headers=None):
            return 200, {}, b"<html><body>maintenance</body></html>"
    with pytest.raises(SchemaDrift):
        rss2.fetch(Html(), {"url": "https://jobs.dkb.de/rss.xml"})


def test_rss2_blocked():
    with pytest.raises(Blocked):
        rss2.fetch(FakeHttp(), {"url": "https://blocked.example/rss.xml"})


# --- greenhouse -----------------------------------------------------------------------------------------------------

def test_greenhouse_list_then_details():
    fetched = greenhouse.fetch(FakeHttp(), {"board": "n26"})
    assert fetched.reported_total == 2 and [i for i, _ in fetched.postings] == ["8473123", "8473124"]
    assert all(p["content"] for _, p in fetched.postings)


def test_greenhouse_skips_detail_closed_in_between():
    class Gone(FakeHttp):
        def get(self, url, params=None, headers=None):
            if url.endswith("/8473123"):
                return 404, {}, b""
            return super().get(url, params, headers)
    fetched = greenhouse.fetch(Gone(), {"board": "n26"})
    assert len(fetched.postings) == 1 and fetched.reported_total == 2


# --- sparkasse -------------------------------------------------------------------------------------------------------

def test_sparkasse_pages_until_count():
    http = FakeHttp()
    fetched = sparkasse.fetch(http, {"limit": 2})
    assert fetched.reported_total == 3 and [i for i, _ in fetched.postings] == ["225216", "225217", "230849"]
    offsets = [p["offset"] for u, p in http.calls if "sparkasse" in u]
    assert offsets == [0, 2]  # second page because count 3 > the first page's 2 items
    single = FakeHttp()
    assert len(sparkasse.fetch(single, {}).postings) == 3  # limit 100: one page suffices


# --- beesite ----------------------------------------------------------------------------------------------------------

def test_beesite_sends_no_search_criteria_and_pages():
    http = FakeHttp()
    fetched = beesite.fetch(http, {"limit": 2})
    assert fetched.reported_total == 2 and [i for i, _ in fetched.postings] == ["61958", "63117"]
    import urllib.parse
    data = [urllib.parse.unquote(u.split("?data=")[1]) for u, _ in http.calls if "beesite" in u]
    assert data and all("SearchCriteria" not in d for d in data)
    assert all('"FirstItem": 1' in d for d in data)


def test_beesite_country_filters_via_lookup_id():
    http = FakeHttp()
    fetched = beesite.fetch(http, {"country": "Deutschland"})
    assert [i for i, _ in fetched.postings] == ["61958"] and fetched.reported_total == 1
    import urllib.parse
    data = [json.loads(urllib.parse.unquote(u.split("?data=")[1])) for u, _ in http.calls if "beesite" in u and "search" in u]
    assert data[0]["SearchCriteria"] == [{"CriterionName": "PositionLocation.Country",
                                          "CriterionValue": "46"}]


def test_beesite_unknown_country_is_schema_drift():
    with pytest.raises(SchemaDrift):
        beesite.fetch(FakeHttp(), {"country": "Atlantis"})


# --- helaba -----------------------------------------------------------------------------------------------------------

def test_helaba_pages_until_total():
    fetched = helaba.fetch(FakeHttp(), {})
    assert fetched.reported_total == 3 and [i for i, _ in fetched.postings] == ["4631", "4632", "4633"]


# --- dzbank -----------------------------------------------------------------------------------------------------------

def test_dzbank_single_call_with_full_payload():
    http = FakeHttp()
    fetched = dzbank.fetch(http, {})
    assert fetched.reported_total == 2 and [i for i, _ in fetched.postings] == ["8199", "8200"]
    assert fetched.postings[0][1]["beschreibung"].startswith("<p>")  # description ships with the list
    assert len(http.calls) == 1  # one request per run, no paging
    assert set(dzbank.REQUIRED) <= set(fetched.postings[0][1])


def test_dzbank_object_payload_is_schema_drift():
    class ObjectBody(FakeHttp):
        def get(self, url, params=None, headers=None):
            if url == dzbank.BASE:
                return 200, {}, json.dumps({"jobs": DZ_JOBS}).encode()
            return super().get(url, params, headers)
    with pytest.raises(SchemaDrift):
        dzbank.fetch(ObjectBody(), {})


def test_dzbank_missing_required_field_is_schema_drift():
    class NoTitle(FakeHttp):
        def get(self, url, params=None, headers=None):
            if url == dzbank.BASE:
                return 200, {}, json.dumps([dict(DZ_JOBS[0], stellenbezeichnung="")]).encode()
            return super().get(url, params, headers)
    with pytest.raises(SchemaDrift):
        dzbank.fetch(NoTitle(), {})


# --- jsonld -----------------------------------------------------------------------------------------------------------

def test_jsonld_sitemap_mode_filters_and_skips_404():
    fetched = jsonld.fetch(FakeHttp(), {"sitemap": "https://jobs.commerzbank.com/sitemap.xml",
                                        "url_contains": "ac=jobad"})
    assert fetched.reported_total == 2  # the contact page was filtered out
    assert [i for i, _ in fetched.postings] == ["61589"]  # 61674 answered 404 and was skipped
    assert fetched.postings[0][1]["title"] == "SAP Support"
    assert fetched.postings[0][1]["source_url"].endswith("id=61589")


def test_jsonld_listing_mode_pages_until_no_new_links_and_reads_list_jsonld():
    fetched = jsonld.fetch(FakeHttp(), {"listing": "https://careers.ing.com/de/jobsuche?p={page}",
                                        "detail_contains": "/de/stellenbeschreibung/"})
    assert fetched.reported_total is None
    titles = [p["title"] for _, p in fetched.postings]
    assert titles == ["Senior CJE", "PM Frankfurt"]  # the second detail's JobPosting is inside a list


def _cb_page(country):
    loc = [{"@type": "Place", "address": {"@type": "PostalAddress", "addressCountry": country}}]
    return ('<html><script type="application/ld+json">'
            + json.dumps({"@type": "JobPosting", "title": f"Job {country}", "jobLocation": loc}) + "</script></html>")


class CountryPages(FakeHttp):
    """Commerzbank-like sitemap: 1 = DE, 2 = BG, 3 = 404, 4 = DE in a single jobLocation object."""
    SITEMAP = (b'<urlset>' + b''.join(f"<url><loc>https://cb.example/?ac=jobad&amp;id={i}</loc></url>".encode()
                                       for i in range(1, 5)) + b'</urlset>')

    def __init__(self, pages=None):
        super().__init__()
        self.pages = pages or {"1": _cb_page("DE"), "2": _cb_page("BG"), "3": None,
                               "4": _cb_page("DE").replace('"jobLocation": [', '"jobLocation": ').replace("}}]", "}}")}

    def get(self, url, params=None, headers=None):
        if url == "https://cb.example/sitemap.xml":
            return 200, {}, self.SITEMAP
        body = self.pages.get(url.rsplit("=", 1)[1])
        return (200, {}, body.encode()) if body else (404, {}, b"")


def test_jsonld_country_keeps_matching_postings_and_lowers_reported_total():
    fetched = jsonld.fetch(CountryPages(), {"sitemap": "https://cb.example/sitemap.xml", "country": "DE"})
    assert [i for i, _ in fetched.postings] == ["1", "4"]  # 2 (BG) dropped, 3 answered 404
    # 4 sitemap URLs minus 1 posting outside DE: the 404 still counts, so the snapshot stays incomplete
    assert fetched.reported_total == 3


def test_jsonld_country_without_address_country_is_schema_drift():
    pages = {"1": _cb_page("DE"), "2": _cb_page("DE").replace('"addressCountry": "DE"', '"x": 1'),
             "3": _cb_page("DE"), "4": _cb_page("DE")}
    with pytest.raises(SchemaDrift):
        jsonld.fetch(CountryPages(pages), {"sitemap": "https://cb.example/sitemap.xml", "country": "DE"})


def test_jsonld_without_mode_is_schema_drift():
    with pytest.raises(SchemaDrift):
        jsonld.fetch(FakeHttp(), {})


def test_jsonld_offset_pagination_steps_by_page_step():
    class OffsetPages(FakeHttp):
        def get(self, url, params=None, headers=None):
            if "jobOffset=" in url:
                offset = int(url.split("jobOffset=")[1])
                num = {0: "1", 15: "2", 30: "3"}.get(offset, "3")  # from offset 45 on: no new links
                return 200, {}, f'<html><body><a href="/JobDetail/x/{num}">x</a></body></html>'.encode()
            num = url.rsplit("/", 1)[1]
            return 200, {}, f'<html><script type="application/ld+json">{{"@type": "JobPosting", "title": "Job {num}"}}</script></html>'.encode()
    fetched = jsonld.fetch(OffsetPages(), {"listing": "https://x.eu/SearchJobs/?jobOffset={page}",
                                           "detail_contains": "JobDetail/", "page_start": 0, "page_step": 15})
    assert [p["title"] for _, p in fetched.postings] == ["Job 1", "Job 2", "Job 3"]
    assert [i for i, _ in fetched.postings] == ["1", "2", "3"]


# --- registry -----------------------------------------------------------------------------------------------------------

def test_bank_sources_are_registered():
    ids = {s.id: s for s in load_sources()}
    assert {"sparkassen", "deutsche_bank", "commerzbank", "kfw", "dkb", "bayernlb", "lbbw", "nordlb",
            "nrw_bank", "vw_bank", "n26", "trade_republic", "helaba", "postbank", "openbank", "ing",
            "hvb", "dzbank"} <= set(ids)
    assert ids["trade_republic"].params["board"] == "traderepublicbank"
    assert ids["vw_bank"].params["url_contains"] == "/VWFS/"
    assert all(s.enabled for name, s in ids.items() if name in
               {"sparkassen", "deutsche_bank", "dkb", "n26", "trade_republic", "helaba"})
