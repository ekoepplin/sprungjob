"""Load and validate `sources.yml` (the registry of employer career sources)."""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .adapters import adapters

DEFAULT_PATH = Path(__file__).with_name("sources.yml")
ID = re.compile(r"^[a-z0-9_]+$")
KEYS = {"id", "company", "ats", "params", "enabled"}


@dataclass(frozen=True)
class Source:
    id: str
    company: str
    ats: str
    params: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True


class RegistryError(ValueError):
    pass


def load_sources(path: Path = DEFAULT_PATH) -> list[Source]:
    """All entries, validated: known keys, snake_case unique ids, a known `ats`, `params` a mapping."""
    entries = yaml.safe_load(path.read_text()) or []
    if not isinstance(entries, list):
        raise RegistryError(f"{path}: expected a list of sources")
    known_ats, seen, sources = set(adapters()), set(), []
    for n, entry in enumerate(entries):
        where = f"{path.name} entry {n}"
        if not isinstance(entry, dict):
            raise RegistryError(f"{where}: expected a mapping")
        if unknown := set(entry) - KEYS:
            raise RegistryError(f"{where}: unknown keys {sorted(unknown)}")
        if missing := {"id", "company", "ats"} - set(entry):
            raise RegistryError(f"{where}: missing keys {sorted(missing)}")
        if not ID.match(str(entry["id"])):
            raise RegistryError(f"{where}: id {entry['id']!r} must be snake_case")
        if entry["id"] in seen:
            raise RegistryError(f"{where}: duplicate id {entry['id']!r}")
        if entry["ats"] not in known_ats:
            raise RegistryError(f"{where}: unknown ats {entry['ats']!r} (known: {sorted(known_ats)})")
        if not isinstance(entry.get("params", {}), dict):
            raise RegistryError(f"{where}: params must be a mapping")
        seen.add(entry["id"])
        sources.append(Source(entry["id"], entry["company"], entry["ats"], entry.get("params") or {},
                              bool(entry.get("enabled", True))))
    return sources
