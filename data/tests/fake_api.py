"""A fake Jobsuche search over a synthetic stock of Jobs. No real BA data: the repo is public.

Behaves like the real API where the pipeline depends on it (docs/sources/jobsuche.md §3, §11):
facet counts on every page, `size` <= 500, `page * size` <= 10,000 (else HTTP 400), newest first,
`veroeffentlichtseit` honoured only for 0/1/7/14/28, and a facet on a filtered dimension ignores that filter.
A list value is multi-valued (`arbeitszeit`): it matches and counts every element. `wo=<city>` matches the Job's
city (`facets["wo"]`); `umkreis` is accepted and ignored.
"""

import datetime as dt
import random
from dataclasses import dataclass, field

from jobsuche.api import check_blocked

FACETS = ["angebotsart", "befristung", "zeitarbeit", "berufsfeld", "branche", "arbeitszeit"]
CITIES = ["Kiel", "Hamburg", "Berlin", "Köln", "Leipzig", "München"]
WINDOWS = {"0": 0, "1": 1, "7": 7, "14": 14, "28": 28}
CAP, MAX_SIZE = 10_000, 500


@dataclass
class FakeJob:
    referenznummer: str
    age_days: int  # days since first publication
    facets: dict  # facet name -> value, or None (no value)
    content: dict = field(default_factory=dict)

    def row(self, today: dt.date) -> dict:
        published = (today - dt.timedelta(days=self.age_days)).isoformat()
        return {"referenznummer": self.referenznummer, "datumErsteVeroeffentlichung": published,
                "aenderungsdatum": f"{published}T09:30:00.000", **self.content}


def make_stock(n_delta: int, n_old: int = 2_000, seed: int = 1) -> list[FakeJob]:
    """`n_delta` Jobs published today or yesterday, `n_old` older ones."""
    rnd = random.Random(seed)
    fields = ["Verkauf"] * 10 + ["Lager"] * 3 + ["Pflege", "Büro", "Bau", "IT", "Gastro", "Handwerk"]
    jobs = []
    for i in range(n_delta + n_old):
        angebotsart = rnd.choice("1111111114")
        facets = {
            "angebotsart": angebotsart,
            "befristung": rnd.choice("1223"),
            "zeitarbeit": rnd.choice(["true", "false", "false"]),
            # Apprenticeships (angebotsart 4) sometimes have no berufsfeld, as in the real data.
            "berufsfeld": None if angebotsart == "4" and rnd.random() < 0.3 else rnd.choice(fields),
            "branche": rnd.choice(["Handel", "Logistik", "Gesundheit", None]),
        }
        content = {"stellenangebotsTitel": f"Testjob {i}", "hauptberuf": f"Testberuf {i % 17}",
                   "stellenlokationen": [{"adresse": {"ort": "Teststadt", "region": "BERLIN"},
                                          "breite": 52.5, "laenge": 13.4}]}
        jobs.append(FakeJob(f"99999-{i:07d}-S", rnd.choice([0, 1]) if i < n_delta else rnd.randint(2, 60),
                            facets, content))
    return jobs


def make_catalog_stock(n_normal: int = 50_000, n_hard: int = 10_500, n_lost: int = 0, seed: int = 2) -> list[FakeJob]:
    """A stock with one hard Cell: `n_hard` Jobs share every single-valued facet, so no exact split gets them
    under 10k. `n_lost` more hard Jobs carry no `arbeitszeit` and no city, so no fallback reaches the old ones."""
    rnd = random.Random(seed)
    hard = {"angebotsart": "1", "befristung": "1", "zeitarbeit": "true", "berufsfeld": "Lager", "branche": "Logistik"}
    jobs = []
    for i in range(n_normal + n_hard + n_lost):
        if i < n_normal:
            facets = {"angebotsart": rnd.choice("1234"), "befristung": rnd.choice("123"),
                      "zeitarbeit": rnd.choice(["true", "false"]),
                      "berufsfeld": rnd.choice(["Verkauf", "Lager", "Pflege", "Büro", "Bau", "IT"]),
                      "branche": rnd.choice(["Handel", "Logistik", "Gesundheit"])}
        else:
            facets = dict(hard)
        if i < n_normal + n_hard:
            facets["arbeitszeit"] = None if rnd.random() < 0.05 else rnd.choice([["vz"], ["vz"], ["tz"], ["vz", "tz"]])
            facets["wo"] = None if rnd.random() < 0.03 else rnd.choice(CITIES)
        else:
            facets["arbeitszeit"] = facets["wo"] = None
        jobs.append(FakeJob(f"99999-{i:07d}-S", rnd.randint(0, 60), facets))
    return jobs


class FakeJobsucheApi:
    def __init__(self, jobs: list[FakeJob], today: dt.date | None = None, facet_hook=None,
                 block_from: int | None = None):
        self.jobs = jobs
        self.today = today or dt.datetime.now(dt.timezone.utc).date()
        self.facet_hook = facet_hook  # (name, counts) -> counts; lets a test corrupt facet counts
        self.block_from = block_from  # from the N-th request on: answer blocked like BA does
        self.requests: list[dict] = []
        self._facet_cache: dict = {}
        self._hits_cache: dict = {}

    def delta_ids(self) -> set[str]:
        return {j.referenznummer for j in self.jobs if j.age_days <= 1}

    def ids(self, params) -> set[str]:
        """The Jobs a fetch of `params` reaches: the newest `CAP` hits."""
        params = {k: str(v) for k, v in params.items()}
        return {j.referenznummer for j in self._hits(params)[:CAP]}

    def _hits(self, filters: dict) -> list[FakeJob]:
        key = tuple(sorted(filters.items()))
        if key not in self._hits_cache:
            self._hits_cache[key] = sorted((j for j in self.jobs if self._matches(j, filters)),
                                           key=lambda j: (j.age_days, j.referenznummer))
        return self._hits_cache[key]

    def _matches(self, job: FakeJob, filters: dict, skip: str | None = None) -> bool:
        for k, v in filters.items():
            if k == skip or k == "umkreis":
                continue
            if k == "veroeffentlichtseit":
                if v in WINDOWS and job.age_days > WINDOWS[v]:
                    return False
                continue
            if k == "quereinstieg":  # the BA facet is backed by the payload flag, not a facet value
                ok = job.content.get("quereinstiegGeeignet") is (v == "true")
                if not ok:
                    return False
                continue
            value = job.facets.get(k)
            values = value if isinstance(value, list) else [value]
            if not set(values) & set(v.split(";")):  # "2;3" = OR
                return False
        return True

    def _facets(self, filters: dict) -> dict:
        key = tuple(sorted(filters.items()))
        if key not in self._facet_cache:
            out = {}
            for name in FACETS:
                counts: dict[str, int] = {}
                for job in self.jobs:
                    value = job.facets.get(name)
                    if value is not None and self._matches(job, filters, skip=name):
                        for v in value if isinstance(value, list) else [value]:
                            counts[v] = counts.get(v, 0) + 1
                if self.facet_hook:
                    counts = self.facet_hook(name, dict(counts))
                out[name] = {"counts": counts, "maxCount": max(counts.values(), default=0)}
            self._facet_cache[key] = out
        return self._facet_cache[key]

    def search(self, params):
        params = {k: str(v) for k, v in params.items()}
        self.requests.append(params)
        if self.block_from is not None and len(self.requests) >= self.block_from:
            headers = {"x-api-blocked": "1"}
            check_blocked(headers, params)
            return 403, headers, {}  # unreachable: check_blocked always raises
        size, page = int(params.pop("size", "25")), int(params.pop("page", "1"))
        unknown = set(params) - set(FACETS) - {"veroeffentlichtseit", "wo", "umkreis", "quereinstieg"}
        if unknown:
            raise ValueError(f"the fake doesn't support {unknown}")
        headers = {"x-api-blocked": "0"}
        if size > MAX_SIZE or page < 1 or page * size > CAP:
            return 400, headers, {"message": "page * size must not exceed 10000"}
        hits = self._hits(params)
        body = {"maxErgebnisse": len(hits), "page": page, "size": size, "facetten": self._facets(params)}
        rows = [j.row(self.today) for j in hits[(page - 1) * size: page * size]]
        if "wo" in params:
            rows = [{**r, "entfernung": 0} for r in rows]
        if rows:
            body["ergebnisliste"] = rows
        return 200, headers, body

    def detail(self, refnr):
        """`pc/v4/jobdetails/{base64(refnr)}` over the synthetic stock: the Job's search row plus the
        detail-only fields (description, hauptberufId). Unknown refnrs answer 404, like removed Jobs."""
        self.requests.append({"jobdetails": refnr})
        if self.block_from is not None and len(self.requests) >= self.block_from:
            headers = {"x-api-blocked": "1"}
            check_blocked(headers, {"jobdetails": refnr})
            return 403, headers, {}  # unreachable: check_blocked always raises
        job = next((j for j in self.jobs if j.referenznummer == refnr), None)
        headers = {"x-api-blocked": "0"}
        if job is None:
            return 404, headers, {}
        body = {**job.row(self.today),
                "stellenangebotsBeschreibung": f"Beschreibung für {refnr}: Synthetic text, no real data.",
                "hauptberufId": abs(hash(refnr)) % 100_000,
                "quereinstiegGeeignet": job.content.get("quereinstiegGeeignet", False),
                # detail-only fields with synthetic fill rates (the fixture check needs some non-null)
                "istBetreut": False,
                "istBehinderungGefordert": False}
        n = abs(hash(refnr))
        if n % 3 == 0:
            body["istPrivateArbeitsvermittlung"] = n % 6 == 0
            body["externeURL"] = "https://example.org/job"
        if n % 5 == 0:
            body["istArbeitnehmerUeberlassung"] = True
        if n % 7 == 0:
            body["allianzpartnerName"] = "Beispiel-Partner"
            body["allianzpartnerUrl"] = "https://example.com/partner"
        return 200, headers, body
