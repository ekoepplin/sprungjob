"""Split a search into Cells of at most 10,000 Jobs (docs/sources/jobsuche.md §11, planner3.py).

Count-only: each request asks for `size=1` and reads the facets. A Cell over the cap is split on the
single-valued facet with the smallest largest bucket whose counts sum exactly to the Cell's count,
so the children are disjoint and cover the parent. The Delta never needs overlapping facets; the Catalog
(catalog.py) asks `plan(..., keep_hard=True)` for the Cells no exact facet splits and covers them itself.
"""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Mapping

from .api import JobsucheApi

CAP = 10_000
# Single-valued facets, verified 2026-12-01: every Job has at most one value.
EXACT_FACETS = ["angebotsart", "befristung", "externestellenboersen", "quereinstieg", "zeitarbeit", "pav",
                "ausbildungsart", "berufsfeld", "branche", "arbeitgeber"]
# Multi-valued facets: their counts sum to >= the Cell's count, and some Jobs carry no value.
OVERLAP_FACETS = ["eintrittsdatum", "arbeitszeit", "beruf", "arbeitsort"]
# The live stock changes between requests: a facet count and the Cell's own count a second later may differ
# (observed: 511,795 vs 511,774). Larger differences mean a wrong assumption and fail the plan.
DRIFT = 0.001
TRUNCATED_AT = {"arbeitgeber": 100, "arbeitsort": 100, "beruf": 100}  # BA returns at most this many values: an incomplete list


class PlanError(RuntimeError):
    pass


class CellTooLarge(PlanError):
    pass


class FacetSumMismatch(PlanError):
    pass


@dataclass(frozen=True)
class Cell:
    params: Mapping[str, str]
    count: int

    @property
    def cell_id(self) -> str:
        return hashlib.sha256(json.dumps(dict(self.params), sort_keys=True).encode()).hexdigest()[:16]


@dataclass
class Plan:
    root: Mapping[str, str]
    root_count: int
    cells: list[Cell]
    requests: int
    hard: list[tuple[dict, int, dict]] = field(default_factory=list)  # (params, count, facets) > CAP, unsplittable


def count(api: JobsucheApi, params: Mapping[str, Any]) -> dict:
    status, _, body = api.search({**params, "size": 1})
    if status != 200:
        raise PlanError(f"HTTP {status} for count request {dict(params)}")
    return body


def _best_split(facets: dict, n: int, used: set[str], names=EXACT_FACETS, exact: bool = True):
    best = None
    for name in names:
        if name in used:  # a facet on a filtered dimension shows unfiltered counts
            continue
        counts = {v: c for v, c in facets.get(name, {}).get("counts", {}).items() if c > 0}
        if len(counts) < 2 or len(counts) >= TRUNCATED_AT.get(name, 10**9) or (exact and sum(counts.values()) != n):
            continue
        largest = max(counts.values())
        if best is None or largest < best[1]:
            best = (name, largest, counts)
    return best


def plan(api: JobsucheApi, root: Mapping[str, str], keep_hard: bool = False) -> Plan:
    requests = 0
    cells: list[Cell] = []
    hard: list[tuple[dict, int, dict]] = []

    def split(params: dict, n: int, facets: dict) -> None:
        nonlocal requests
        if n <= CAP:
            cells.append(Cell(params, n))
            return
        best = _best_split(facets, n, set(params))
        if best is None and keep_hard:
            hard.append((params, n, facets))
            return
        if best is None:
            raise CellTooLarge(f"Cell {params} has {n} Jobs (> {CAP}) and no single-valued facet splits it")
        name, _, counts = best
        for value, expected in counts.items():
            child = {**params, name: value}
            if expected <= CAP:
                cells.append(Cell(child, expected))
                continue
            body = count(api, child)
            requests += 1
            actual = body["maxErgebnisse"]
            if abs(actual - expected) > DRIFT * expected:
                raise FacetSumMismatch(f"facet {name}={value} says {expected}, the Cell reports {actual}")
            split(child, actual, body.get("facetten", {}))  # its own count matches its own facets

    body = count(api, root)
    requests += 1
    root_count = body["maxErgebnisse"]
    split(dict(root), root_count, body.get("facetten", {}))
    return Plan(dict(root), root_count, cells, requests, hard)
