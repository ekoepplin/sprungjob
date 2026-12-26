#!/usr/bin/env python3
"""Bytes billed per dbt build (#198): what each model and test cost on BigQuery.

Reads `adapter_response.bytes_billed` from a dbt run_results.json:
    python3 scripts/bytes_billed_report.py [target/run_results.json]

Prints a markdown report (total + the most expensive nodes) and appends it to
$GITHUB_STEP_SUMMARY when set. Emits a GitHub `::warning::` when the total exceeds
BYTES_BILLED_WARN_GIB (default 8), so growth shows up before the daily quota
(QueryUsagePerDay, 50 GiB) stops all queries. Never fails the build. Stdlib only.

Caveat: dbt reports the main statement of each node. Side statements, e.g. the temp
table an incremental model builds before its MERGE, are not in run_results.json, so the
total is a lower bound. Cloud Monitoring `scanned_bytes_billed` has the full figure.
"""
import json
import os
import sys

GIB = 2**30
TOP = 15


def bytes_billed(result):
    """bytes_billed of one node, None when the adapter did not report it (DuckDB, skipped)."""
    resp = result.get("adapter_response") or {}
    value = resp.get("bytes_billed")
    return int(value) if value is not None else None


def report(run_results, warn_gib):
    """(markdown, total_bytes or None)."""
    rows = []
    for r in run_results.get("results", []):
        b = bytes_billed(r)
        if b is not None:
            rows.append((b, r.get("unique_id", "?"), r.get("status", "?")))
    if not rows:
        return "### Bytes billed (#198)\n\nNo `bytes_billed` in run_results.json (not BigQuery, or nothing ran).\n", None

    rows.sort(reverse=True)
    total = sum(b for b, _, _ in rows)
    by_kind = {}
    for b, uid, _ in rows:
        kind = uid.split(".", 1)[0]
        by_kind[kind] = by_kind.get(kind, 0) + b

    lines = [
        "### Bytes billed (#198)",
        "",
        f"**Total: {total / GIB:.2f} GiB** over {len(rows)} nodes (warn above {warn_gib:g} GiB; "
        "main statements only, a lower bound).",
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
    try:
        with open(path) as f:
            run_results = json.load(f)
    except (OSError, ValueError) as e:
        print(f"::warning::bytes billed report: cannot read {path}: {e}")
        return 0

    md, total = report(run_results, warn_gib)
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
