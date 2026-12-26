#!/usr/bin/env python3
"""Bytes billed per dbt build (#198): what each model and test cost on BigQuery.

    BQ_ACCESS_TOKEN=... python3 scripts/bytes_billed_report.py [target/run_results.json]

dbt 2.0.19 (ADBC) puts no `bytes_billed` in run_results.json and reports
`bytes_processed: 0`, but each result carries the BigQuery `job_id`. So the script asks
the BigQuery API (jobs.get; a job's creator may always read it, no extra IAM) for
`statistics.query.totalBytesBilled` of every job. A `bytes_billed` in adapter_response
(dbt 1.x) is used as is.

Prints a markdown report (total + the most expensive nodes) and appends it to
$GITHUB_STEP_SUMMARY when set. Emits a GitHub `::warning::` when the total exceeds
BYTES_BILLED_WARN_GIB (default 8), so growth shows up before the daily quota
(QueryUsagePerDay, 50 GiB) stops all queries. Never fails the build. Stdlib only.

Caveat: dbt records one job per node (the main statement). Side statements, e.g. the temp
table an incremental model builds before its MERGE, are missing, so the total is a lower
bound. Cloud Monitoring `scanned_bytes_billed` has the full figure.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

GIB = 2**30
TOP = 15
JOBS_URL = "https://bigquery.googleapis.com/bigquery/v2/projects/{project}/jobs/{job}?location={location}"


def fetch_job_bytes(project, job_id, location, token):
    """totalBytesBilled of one BigQuery job, None when the API does not say."""
    url = JOBS_URL.format(project=urllib.parse.quote(project), job=urllib.parse.quote(job_id),
                          location=urllib.parse.quote(location))
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        job = json.load(resp)
    value = (job.get("statistics", {}).get("query") or {}).get("totalBytesBilled")
    return int(value) if value is not None else None


def node_bytes(result, fetch):
    """Bytes billed of one node. `fetch(project, job_id, location)` looks a job up; None = unknown."""
    resp = result.get("adapter_response") or {}
    if resp.get("bytes_billed") is not None:
        return int(resp["bytes_billed"])
    if resp.get("job_id") and fetch is not None:
        try:
            return fetch(resp.get("project_id", ""), resp["job_id"], resp.get("location", ""))
        except (urllib.error.URLError, OSError, ValueError) as e:
            print(f"jobs.get {resp['job_id']}: {e}", file=sys.stderr)
    return None


def collect(run_results, fetch=None):
    """[(bytes, unique_id, status)] for every node with a known figure, plus the count without one."""
    results = run_results.get("results", [])
    with ThreadPoolExecutor(max_workers=8) as pool:
        figures = list(pool.map(lambda r: node_bytes(r, fetch), results))
    rows = [(b, r.get("unique_id", "?"), r.get("status", "?"))
            for b, r in zip(figures, results) if b is not None]
    return rows, len(results) - len(rows)


def report(rows, unknown, warn_gib):
    """(markdown, total_bytes or None)."""
    if not rows:
        return ("### Bytes billed (#198)\n\nNo bytes billed known for any node "
                f"({unknown} without a figure: not BigQuery, no token, or nothing ran).\n"), None

    rows = sorted(rows, reverse=True)
    total = sum(b for b, _, _ in rows)
    by_kind = {}
    for b, uid, _ in rows:
        kind = uid.split(".", 1)[0]
        by_kind[kind] = by_kind.get(kind, 0) + b

    lines = [
        "### Bytes billed (#198)",
        "",
        f"**Total: {total / GIB:.2f} GiB** over {len(rows)} nodes (warn above {warn_gib:g} GiB; "
        "main statements only, a lower bound)." + (f" {unknown} nodes without a figure." if unknown else ""),
        "",
        " · ".join(f"{k}: {v / GIB:.2f} GiB" for k, v in sorted(by_kind.items())),
        "",
        "| GiB | node | status |",
        "|---:|---|---|",
    ]
    lines += [f"| {b / GIB:.3f} | `{uid}` | {status} |" for b, uid, status in rows[:TOP]]
    return "\n".join(lines) + "\n", total


def main(argv):
    path = argv[1] if len(argv) > 1 else "target/run_results.json"
    warn_gib = float(os.environ.get("BYTES_BILLED_WARN_GIB", "8"))
    token = os.environ.get("BQ_ACCESS_TOKEN")
    try:
        with open(path) as f:
            run_results = json.load(f)
    except (OSError, ValueError) as e:
        print(f"::warning::bytes billed report: cannot read {path}: {e}")
        return 0

    fetch = (lambda p, j, loc: fetch_job_bytes(p, j, loc, token)) if token else None
    md, total = report(*collect(run_results, fetch), warn_gib)
    print(md)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(md)
    if total is not None and total > warn_gib * GIB:
        print(f"::warning::dbt build billed {total / GIB:.2f} GiB (> {warn_gib:g} GiB). "
              "Daily quota is 50 GiB; see #198.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
