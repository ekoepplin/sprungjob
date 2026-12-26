"""Walk the ESCO skills pillar for one version: hierarchy concepts, then every skill below them.

The API has no bulk export. The walk starts at the top concepts of the skills scheme, follows
`narrowerConcept` / `narrowerSkill`, and fetches skills 50 per request. For v1.2.1 that is ~1,050
requests, 13,939 skills and 768 hierarchy concepts. Completeness is checked against the skill
count `search` reports for the same version.
"""

import collections
from dataclasses import dataclass, field
from typing import Any

from .api import Api

SCHEME = "http://data.europa.eu/esco/concept-scheme/skills"
BATCH = 50


@dataclass
class Crawl:
    version: str
    concepts: dict[str, dict[str, Any]] = field(default_factory=dict)
    skills: dict[str, dict[str, Any]] = field(default_factory=dict)
    requests: int = 0
    reported_total: int | None = None

    @property
    def complete(self) -> bool:
        return self.reported_total is not None and len(self.skills) == self.reported_total


def _links(links: dict, key: str) -> list[dict]:
    value = links.get(key, [])
    return [value] if isinstance(value, dict) else list(value)


def _uris(links: dict, key: str) -> list[str]:
    return [x["uri"] for x in _links(links, key)]


def _titles(links: dict, key: str) -> list[str]:
    return [x.get("title") for x in _links(links, key)]


def _de(value: Any) -> Any:
    return value.get("de") if isinstance(value, dict) else None


def _skill(uri: str, x: dict) -> dict[str, Any]:
    links = x.get("_links", {})
    desc = _de(x.get("description"))
    return {
        "uri": uri,
        "label": _de(x.get("preferredLabel")),
        "alt": _de(x.get("alternativeLabel")) or [],
        "hidden": _de(x.get("hiddenLabel")) or [],
        "desc": desc.get("literal") if isinstance(desc, dict) else None,
        "type": (_titles(links, "hasSkillType") or [None])[0],
        "reuse": (_titles(links, "hasReuseLevel") or [None])[0],
        "broader": _uris(links, "broaderHierarchyConcept") + _uris(links, "broaderSkill"),
        "status": x.get("status"),
    }


def crawl(api: Api, version: str) -> Crawl:
    result = Crawl(version)
    lang = [("language", "de"), ("selectedVersion", version)]

    def get(path, params):
        result.requests += 1
        return api.get(path, params + lang)

    top = get("resource/taxonomy", [("uri", SCHEME)])
    queue = collections.deque(_uris(top["_links"], "hasTopConcept"))
    seen: set[str] = set()
    pending: list[str] = []

    def enqueue_skill(uri: str) -> None:
        if uri not in seen:
            seen.add(uri)
            pending.append(uri)

    while queue or pending:
        while queue:
            uri = queue.popleft()
            if uri in seen:
                continue
            seen.add(uri)
            x = get("resource/concept", [("uri", uri)])
            if x.get("className") == "Skill":  # a top concept that is a skill itself
                pending.append(uri)
                continue
            links = x.get("_links", {})
            result.concepts[uri] = {"uri": uri, "label": x.get("title"), "code": x.get("code"),
                                    "broader": _uris(links, "broaderConcept")}
            queue.extend(u for u in _uris(links, "narrowerConcept") if u not in seen)
            for u in _uris(links, "narrowerSkill"):
                enqueue_skill(u)
        while pending:
            batch, pending[:] = pending[:BATCH], pending[BATCH:]
            data = get("resource/skill", [("uris", u) for u in batch])
            for uri, x in data.get("_embedded", {}).items():
                result.skills[uri] = _skill(uri, x)
                for u in _uris(x.get("_links", {}), "narrowerSkill"):
                    enqueue_skill(u)

    total = get("search", [("type", "skill"), ("limit", "1")])
    result.reported_total = total.get("total")
    return result
