"""Synthetic career-site payloads for the dbt fixture (#215): one source per ATS adapter, two days.

The payload shapes copy the real responses field for field (prod snapshot 2026-12-27, trimmed), so the
dbt staging models read the same JSON paths as in production. Every value is made up: the repo is
public, synthetic data only. The source ids are the production ids (seed careers_source_defaults
applies to them); company names and every payload value are invented. `fetchers(day)` replaces careers.adapters.adapters() in make_raw_fixture.

Day 2 differs from day 1:
- sparkasse: posting 9002 is gone (closed);
- beesite: posting 7001 has a new title (a new version of the same posting);
- jsonld (commerzbank): posting 6104 is new;
- workday: the source is blocked, so its day-1 snapshot stays the latest good one.
"""

from typing import Any, Callable, Mapping

from careers.adapters import Fetched
from careers.http import Blocked
from careers.registry import Source

DAY1, DAY2 = 1, 2

SOURCES = [
    Source("sparkassen", "Beispiel-Sparkassengruppe", "sparkasse"),
    Source("deutsche_bank", "Beispiel Bank AG", "beesite", {"language": "DE", "country": "Deutschland"}),
    Source("commerzbank", "Beispielbank", "jsonld", {"sitemap": "https://jobs.example/sitemap.xml", "country": "DE"}),
    Source("hvb", "Beispiel Hypobank", "jsonld", {"listing": "https://hypo.example/?o={page}"}),
    Source("dkb", "Beispiel Direktbank", "rss2", {"url": "https://jobs.example/rss.xml"}),
    Source("vw_bank", "Beispiel Autobank", "rss2", {"url": "https://auto.example/rss.xml"}),
    Source("n26", "Beispiel Neobank", "greenhouse", {"board": "beispiel"}),
    Source("helaba", "Beispiel Landesbank", "helaba"),
    Source("dzbank", "Beispiel Verbundbank", "dzbank"),
    Source("airbus", "Beispiel Flugzeugbau", "workday", {"host": "x.wd3.example", "tenant": "x", "site": "X"}),
    Source("sap", "Beispiel Software", "smartrecruiters", {"company_id": "Beispiel"}),
    Source("adidas", "Beispiel Sport", "rss_j2w", {"url": "https://sport.example/feed.xml"}),
]


def _sparkasse(day):
    def posting(pid, title, city, zip_code, client):
        return str(pid), {
            "id": pid, "title": title, "status": "active", "createdAt": "2026-01-02T10:13:26.164Z",
            "address": {"city": city, "zipCode": zip_code, "state": "Hessen", "street": "Musterweg 1"},
            "client": {"name": client, "bankCode": "50050000", "union": {"name": "SGVHT"}},
            "contact": {"firstName": "Erika", "lastName": "Muster", "email": "erika@example.org"},
            "contentSections": [
                {"type": "aboutUs", "headline": "Über uns", "content": "<div><p>Wir sind eine Beispielsparkasse.</p></div>"},
                {"type": "yourTasks", "headline": "Aufgaben", "content": "<ul><li>Kundenberatung</li><li>Kassensysteme bedienen</li></ul>"},
                {"type": "yourProfile", "headline": "Profil", "content": "<p>Führerschein Klasse B &amp; Teamfähigkeit</p>"},
            ],
            "careerWebsite": "https://karriere.example/", "occupationalCategories": [{"id": 2, "title": "Vertrieb"}],
        }
    rows = [posting(9001, "Kundenberater (m/w/d)", "Frankfurt am Main", "60311", "Beispielsparkasse Frankfurt"),
            posting(9002, "Ausbildung Bankkaufmann (m/w/d) 2027", "Offenbach", "63065", "Beispielsparkasse Offenbach")]
    if day == DAY2:
        rows = rows[:1]
    return Fetched(rows, len(rows))


def _beesite(day):
    title = "Berater Personal Banking (d/m/w)" if day == DAY1 else "Senior Berater Personal Banking (d/m/w)"
    rows = [("7001", {"PositionID": "7001", "PositionTitle": title, "OrganizationName": "Musterstadt",
                      "PositionLocation": [{"CityName": "Musterstadt", "CountryName": "Deutschland"}],
                      "PositionURI": "/index.php?ac=jobad&id=7001", "PublicationStartDate": "2026-01-03",
                      "PositionSchedule": [{"Name": "Vollzeit"}]}),
            ("7002", {"PositionID": "7002", "PositionTitle": "Spezialist Bankberatung", "OrganizationName": "Beispielheim",
                      "PositionLocation": [{"CityName": "Beispielheim", "CountryName": "Deutschland"}],
                      "PositionURI": "/index.php?ac=jobad&id=7002", "PublicationStartDate": "2026-01-04"})]
    return Fetched(rows, len(rows))


def _jobposting(url, title, country=None, city=None, zip_code=None, description=None):
    posting = {"@context": "http://schema.org/", "@type": "JobPosting", "title": title, "datePosted": "2026-01-02",
               "hiringOrganization": {"@type": "Organization", "name": "Beispielbank AG"}, "source_url": url}
    if country:
        posting["jobLocation"] = [{"@type": "Place", "address": {
            "@type": "PostalAddress", "addressCountry": country, "addressLocality": city, "postalCode": zip_code}}]
    if description:
        posting["description"] = description
    return posting


def _jsonld(day):
    rows = [("6101", _jobposting("https://jobs.example/?ac=jobad&id=6101", "Ausbildung Bankkauffrau/Bankkaufmann (m/w/divers)",
                                 "DE", "Musterstadt", 12345, "&lt;p&gt;Du lernst &lt;b&gt;Kundenberatung&lt;/b&gt;.&lt;/p&gt;")),
            ("6102", _jobposting("https://jobs.example/?ac=jobad&id=6102", "Kreditanalyst (m/w/d)",
                                 "DE", "Beispielheim", "54321", "<p>Kreditanalyse und Excel</p>"))]
    if day == DAY2:
        rows.append(("6104", _jobposting("https://jobs.example/?ac=jobad&id=6104", "IT-Sicherheit (m/w/d)",
                                         "DE", "Musterstadt", "12345", "<p>Netzwerktechnik</p>")))
    # the adapter's `country: DE` already dropped the foreign postings, so reported = sitemap URLs - foreign
    return Fetched(rows, len(rows))


def _jsonld_noloc(day):
    rows = [("117001", {"@context": "https://schema.org/", "@type": "JobPosting", "title": "Werkstudent (m/w/d) Immobilien",
                        "datePosted": "2026-01-01", "employmentType": "Stellenausschreibung",
                        "source_url": "https://hypo.example/JobDetail/Werkstudent/117001"})]
    return Fetched(rows, None)


def _rss2(day):
    rows = [("982001", {"title": "Finanzierungsberater (m/w/d) (Musterstadt, BE, DE, 10557)", "g:id": "982001",
                        "guid": "982001", "g:employer": "Beispiel Direktbank AG", "g:location": "Musterstadt, BE, DE, 10557",
                        "g:expiration_date": "2026-02-26", "link": "https://jobs.example/job/Musterstadt-Berater/982001/",
                        "description": "&lt;style type=&quot;text/css&quot;&gt;html { line-height: 1.5 }&lt;/style&gt;"
                                       "&lt;p&gt;Baufinanzierung beraten&lt;/p&gt;"}),
            ("982002", {"title": "Kreditsachbearbeiter (m/w/d) (Beispielheim, HE, DE)", "g:id": "982002", "guid": "982002",
                        "g:employer": "Beispiel Direktbank AG", "g:location": "Beispielheim, HE, DE",
                        "link": "https://jobs.example/job/Beispielheim-Kredit/982002/", "description": "<p>Kredite</p>"})]
    return Fetched(rows, len(rows))


def _rss2_global(day):
    rows = [("146001", {"title": "Customer Support (Musterstadt, NI, DE, 38112)", "g:id": "146001", "guid": "146001",
                        "g:employer": "Beispiel Auto AG", "g:location": "Musterstadt, NI, DE, 38112",
                        "link": "https://auto.example/BANK/job/Musterstadt-Support/146001/", "description": "<p>Support</p>"}),
            ("146002", {"title": "Customer Experience Specialist (Milano, Milano, IT)", "g:id": "146002", "guid": "146002",
                        "g:employer": "Beispiel Auto AG", "g:location": "Milano, Milano, IT",
                        "link": "https://auto.example/BANK/job/Milano-CX/146002/", "description": "<p>CX</p>"})]
    return Fetched(rows, len(rows))


def _greenhouse(day):
    def posting(pid, title, office):
        return str(pid), {"id": pid, "title": title, "company_name": "Beispiel Neobank",
                          "absolute_url": f"https://neobank.example/careers/{pid}", "first_published": "2026-01-02T11:07:00-05:00",
                          "updated_at": "2026-01-03T03:48:50-05:00", "location": {"name": office.split(",")[0]},
                          "offices": [{"id": 1, "name": office.split(",")[0], "location": office}],
                          "content": "&lt;h2&gt;About&lt;/h2&gt;&lt;p&gt;Python und SQL&lt;/p&gt;"}
    rows = [posting(8401, "Data Analyst", "Berlin, Berlin, Germany"), posting(8402, "AFC Analyst", "Madrid, Madrid, Spain")]
    return Fetched(rows, len(rows))


def _helaba(day):
    rows = [("4631", {"nid": 4631, "title": "Anwendungsbetreuung SAP (m/w/d)", "url": "/de/karriere/jobs/anwendungsbetreuung-sap",
                      "date": "02.01.2026", "datetime": "2026-01-02", "location": "Musterstadt",
                      "details": ["Unbefristet, Vollzeit"], "label": "Stellenausschreibung"})]
    return Fetched(rows, len(rows))


def _dzbank(day):
    def posting(rid, title, city, level, published):
        return str(rid), {"jobReqId": str(rid), "funktionsgebiet": "Zentralbereich", "standort": f"{city}, DE",
                          "stellenbezeichnung": title,
                          "beschreibung": "<p>Beispielhafte <b>Stellenbeschreibung</b> mit Kundenberatung &amp; Excel.</p>",
                          "karrierelevel": level, "publiziert": published,
                          "joblink": f"https://career5.successfactors.eu/career?career_job_req_id={rid}"}
    rows = [posting(8101, "Berater Vermögensberatung (m/w/d)", "Musterstadt", "Berufserfahren", "02.01.2026"),
            posting(8102, "Werkstudent Data Engineering (m/w/d)", "Beispielheim", "Studentische Tätigkeit", "03.01.2026")]
    if day == DAY2:
        rows = rows[:1]  # 8102 is gone on day 2: presence logic sees a closed posting
    return Fetched(rows, len(rows))


def _workday(day):
    if day == DAY2:
        raise Blocked("HTTP 429 for https://x.wd3.example/wday/cxs/x/X/jobs")
    rows = [("JR001", {"externalPath": "/job/Musterstadt/Engineer_JR001",
                       "hiringOrganization": {"name": "0001 Beispiel Flugzeugbau GmbH"},
                       "jobPostingInfo": {"id": "wd1", "title": "Manufacturing Engineer (m/w/d)", "jobReqId": "JR001",
                                          "startDate": "2026-01-02", "location": "Musterstadt",
                                          "jobDescription": "<p><b>Tätigkeit:</b> Fertigung planen</p>",
                                          "externalUrl": "https://x.wd3.example/X/job/Musterstadt/Engineer_JR001",
                                          "jobRequisitionLocation": {"descriptor": "Musterstadt",
                                                                     "country": {"alpha2Code": "DE", "descriptor": "Deutschland"}},
                                          "country": {"descriptor": "Deutschland"}}})]
    return Fetched(rows, len(rows))


def _smartrecruiters(day):
    rows = [("744001", {"id": "744001", "name": "Sales Expert (f/m/d)", "releasedDate": "2026-01-02T09:37:59.021Z",
                        "company": {"identifier": "Beispiel", "name": "Beispiel Software GmbH"},
                        "location": {"city": "Musterstadt", "country": "de", "postalCode": "20095", "remote": False},
                        "postingUrl": "https://jobs.sr.example/Beispiel/744001",
                        "jobAd": {"sections": {"companyDescription": {"title": "Company", "text": "<p>Wir</p>"},
                                               "jobDescription": {"title": "Job", "text": "<p>Vertrieb</p>"},
                                               "qualifications": {"title": "Qualifications", "text": "<p>Englisch</p>"},
                                               "additionalInformation": {"title": "More", "text": ""}}}})]
    return Fetched(rows, len(rows))


def _rss_j2w(day):
    rows = [("332001", {"referencenumber": "332001", "title": "Sales Associate", "company": "Beispiel Sport",
                        "city": "Musterstadt", "state": "BY", "country": "Germany", "date": "Fri, Jan 2, 2026 12:00 AM",
                        "url": "https://sport.example/job/Musterstadt-Sales/332001/", "description": "<p>Verkauf</p>"}),
            ("332002", {"referencenumber": "332002", "title": "Sales associate", "company": "Beispiel Sport",
                        "city": "Madrid", "state": "MD", "country": "Spain", "date": "Fri, May 28, 2021 12:00 AM",
                        "url": "https://sport.example/job/Madrid-Sales/332002/", "description": "<p>Ventas</p>"})]
    return Fetched(rows, len(rows))


_BY_ATS: dict[str, Callable[[int], Fetched]] = {
    "sparkasse": _sparkasse, "beesite": _beesite, "rss2": _rss2, "greenhouse": _greenhouse, "helaba": _helaba,
    "dzbank": _dzbank, "workday": _workday, "smartrecruiters": _smartrecruiters, "rss_j2w": _rss_j2w,
}
_BY_SOURCE = {"commerzbank": _jsonld, "hvb": _jsonld_noloc, "vw_bank": _rss2_global}


def fetchers(day: int) -> dict[str, Callable[[Any, Mapping[str, Any]], Fetched]]:
    """A registry like careers.adapters.adapters(): ats -> fetch(http, params). Sources sharing an ATS
    are told apart by their params (unique per ATS in the fixture)."""
    by_key = {(s.ats, repr(sorted(s.params.items()))): s.id for s in SOURCES}

    def fetch_for(ats):
        def fetch(_http, params):
            source_id = by_key[(ats, repr(sorted(params.items())))]
            return (_BY_SOURCE.get(source_id) or _BY_ATS[ats])(day)
        return fetch
    return {s.ats: fetch_for(s.ats) for s in SOURCES}
