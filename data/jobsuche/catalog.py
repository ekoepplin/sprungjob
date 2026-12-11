"""Catalog: Cells that together cover every Job in the Jobsuche, planned once, stored with a version.

docs/sources/jobsuche.md §11 (partition plan), ADR 0005. Most Jobs split into exact, disjoint Cells
(`kind = slice`). A hard parent that no single-valued facet gets under 10k is covered by a fallback chain,
measured by fetching: overlapping facet (`group` per value) -> the parent's newest 10k (`group`) -> geo
circles (`geo`, presence only). Cells go into 7 Slices balanced by planned Job count; the daily run (#26)
fetches one Slice.
"""

import json
import logging
import tempfile

import dlt
import pyarrow.parquet as pq

from .api import ApiBlocked, JobsucheApi
from .pipeline import DATASET, PIPELINE_NAME, _CountingApi, fetch_cell
from .planner import CAP, OVERLAP_FACETS, Cell, PlanError, _best_split, plan

log = logging.getLogger(__name__)

SLICES = 7
MIN_COVERAGE = 0.995
CIRCLES = ["Kiel", "Rostock", "Hamburg", "Berlin", "Hannover", "Münster", "Köln", "Kassel", "Leipzig", "Dresden",
           "Frankfurt am Main", "Nürnberg", "Saarbrücken", "Stuttgart", "München", "Freiburg im Breisgau",
           "Regensburg"]
COLUMNS = {"catalog_version": {"data_type": "bigint"}, "slice": {"data_type": "bigint"},
           "planned_count": {"data_type": "bigint"}}


class CoverageTooLow(PlanError):
    pass


def _fallback(api: JobsucheApi, params: dict, n: int, facets: dict) -> tuple[list[tuple[str, Cell]], int]:
    """Cover one hard parent: add fallback steps while Jobs are missing. Returns its Cells and the Jobs reached."""
    steps = []
    overlap = _best_split(facets, n, set(params), OVERLAP_FACETS, exact=False)
    if overlap:
        name, _, counts = overlap
        steps.append([("group", Cell({**params, name: value}, 0)) for value in counts])
    steps.append([("group", Cell(params, 0))])  # the parent's newest 10k
    steps.append([("geo", Cell({**params, "wo": city, "umkreis": "200"}, 0)) for city in CIRCLES])

    cells, seen = [], set()
    for step in steps:
        if len(seen) >= n:
            break
        for kind, cell in step:
            jobs, fetch, blocked = fetch_cell(api, cell, "plan", "plan", kind)
            if blocked:
                raise ApiBlocked(f"BA blocked the plan while fetching {dict(cell.params)}; nothing written")
            seen |= {j["referenznummer"] for j in jobs}
            cells.append((kind, Cell(cell.params, min(fetch["reported_count"], CAP))))
    return cells, len(seen)


def _assign(units: list[tuple[int, list[tuple[str, Cell]]]]) -> list[tuple[int, str, Cell]]:
    """Largest unit first into the currently smallest Slice. A unit's Cells stay together."""
    load, out = [0] * SLICES, []
    for weight, cells in sorted(units, key=lambda u: -u[0]):
        s = load.index(min(load))
        load[s] += weight
        out += [(s, kind, cell) for kind, cell in cells]
    return out


def _pipeline(destination, pipelines_dir: str | None):
    return dlt.pipeline(pipeline_name=PIPELINE_NAME, destination=destination, dataset_name=DATASET,
                        pipelines_dir=pipelines_dir)


def _newest(destination) -> tuple[int | None, list[dict]]:
    """The newest `catalog_version` among completed loads (`_dlt_loads.status = 0`) and its rows."""
    with tempfile.TemporaryDirectory() as tmp:
        client = _pipeline(destination, tmp).destination_client()
        fs, root = client.fs_client, client.dataset_path.rstrip("/")
        done = {json.loads(line)["load_id"] for f in fs.glob(f"{root}/_dlt_loads/*.jsonl")
                for line in fs.read_text(f).splitlines() if line and json.loads(line)["status"] == 0}
        rows = [r for f in fs.glob(f"{root}/cells/dt=*/*.parquet")
                for r in pq.read_table(f, filesystem=fs).to_pylist() if r["_dlt_load_id"] in done]
    version = max((r["catalog_version"] for r in rows), default=None)
    return version, [r for r in rows if r["catalog_version"] == version]


def current_catalog(destination) -> list[dict]:
    """The Cells of the newest Catalog version; empty when no Catalog exists."""
    return _newest(destination)[1]


def run_plan(api: JobsucheApi, destination, pipelines_dir: str | None = None):
    """Plan the Catalog and load it as table `cells` with `catalog_version` = newest + 1.

    Coverage below `MIN_COVERAGE` raises `CoverageTooLow` before anything is written; so does a block.
    """
    api = _CountingApi(api)
    p = plan(api, {}, keep_hard=True)
    units = [(c.count, [("slice", c)]) for c in p.cells]
    reached = 0
    for params, n, facets in p.hard:
        cells, r = _fallback(api, params, n, facets)
        log.info("Hard Cell %s: %s Jobs, %s reached with %s fallback Cells", params, n, r, len(cells))
        units.append((n, cells))
        reached += r
    coverage = (sum(c.count for c in p.cells) + reached) / p.root_count
    log.info("Plan: %s count requests, %s page requests, coverage %.4f of %s Jobs", p.requests,
             api.requests - p.requests, coverage, p.root_count)
    if coverage < MIN_COVERAGE:
        raise CoverageTooLow(f"the Catalog covers {coverage:.2%} of {p.root_count} Jobs (< {MIN_COVERAGE:.1%})")

    version = (_newest(destination)[0] or 0) + 1
    rows = [{"catalog_version": version, "cell_id": cell.cell_id, "slice": s, "kind": kind,
             "params": json.dumps(dict(cell.params), ensure_ascii=False, sort_keys=True),
             "planned_count": cell.count} for s, kind, cell in _assign(units)]
    log.info("Catalog version %s: %s Cells in %s Slices", version, len(rows), SLICES)
    resource = dlt.resource(rows, name="cells", write_disposition="append", columns=COLUMNS)
    return _pipeline(destination, pipelines_dir).run(
        dlt.source(lambda: [resource], name=PIPELINE_NAME, max_table_nesting=0)(), loader_file_format="parquet")
