"""Fake ESCO REST API (#184): a tiny skills pillar, used by test_esco.py and the raw fixture.

Synthetic: labels and URIs are made up (`…/skill/fake-…`), the shape is the real API's.
Two hierarchy levels; S3 hangs below skill S1 (narrowerSkill); S1 is listed twice; S2 is transversal.
"""

from esco.crawl import SCHEME

S = "http://data.europa.eu/esco/skill/fake-"


def link(*uris):
    return [{"uri": u, "title": u} for u in uris]


SKILLS = {
    S + "S1": ("Registrierkasse bedienen", ["Kasse bedienen", "Kassensystem bedienen"], ["Kasse"], "Fähigkeit/Kompetenz",
               "sektorspezifische Fähigkeiten und Kompetenzen"),
    S + "S2": ("im Team arbeiten", ["Teamarbeit"], [], "Fähigkeit/Kompetenz", "Querschnittsfähigkeiten und -kompetenzen"),
    S + "S3": ("Tagesabrechnung machen", [], [], "Fähigkeit/Kompetenz", "sektorspezifische Fähigkeiten und Kompetenzen"),
}


class FakeEscoApi:
    def __init__(self, version="v1.2.1", total=len(SKILLS)):
        self.version, self.total, self.calls = version, total, []

    def get(self, path, params):
        p = dict(params)
        self.calls.append((path, p))
        assert p["language"] == "de" and p["selectedVersion"] == self.version
        if path == "resource/taxonomy":
            assert p["uri"] == SCHEME
            return {"_links": {"hasTopConcept": link(S + "C1")}}
        if path == "resource/concept":
            return {
                S + "C1": {"className": "Concept", "title": "Fähigkeiten", "code": "S",
                           "_links": {"narrowerConcept": link(S + "C2"), "narrowerSkill": link(S + "S1")}},
                S + "C2": {"className": "Concept", "title": "Zusammenarbeit", "code": "S1",
                           "_links": {"broaderConcept": {"uri": S + "C1"},
                                      "narrowerSkill": link(S + "S2", S + "S1")}},
            }[p["uri"]]
        if path == "resource/skill":
            uris = [v for k, v in params if k == "uris"]
            return {"_embedded": {u: self.skill(u) for u in uris}}
        if path == "search":
            return {"total": self.total}
        raise AssertionError(path)

    @staticmethod
    def skill(uri):
        label, alt, hidden, kind, reuse = SKILLS[uri]
        links = {"hasSkillType": {"title": kind}, "hasReuseLevel": {"title": reuse},
                 "broaderHierarchyConcept": link(S + "C1")}
        if uri == S + "S1":
            links["narrowerSkill"] = link(S + "S3")
        return {"preferredLabel": {"de": label}, "alternativeLabel": {"de": alt}, "hiddenLabel": {"de": hidden},
                "description": {"de": {"literal": "Beschreibung " + label}}, "status": "released", "_links": links}
