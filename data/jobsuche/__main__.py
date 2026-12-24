"""CLI: `uv run python -m jobsuche {delta,plan,daily,details,check} [--bucket-url URL] [--budget N] [--daily-cap N]`.

`plan` writes the next Catalog version; `daily` fetches the Delta + the next Slice of the newest Catalog (at most
once per UTC day); `details` fetches Job details (career changers first, then all others, #166) up to `--budget`, at most `--daily-cap` a
UTC day across runs (#141); `check` lists missed days and writes them to $GITHUB_OUTPUT (`missed_days=YYYY-MM-DD,...`).
The loading modes write `loaded=true|false` there (`false`: today's daily run was already done, nothing fetched);
`details` also writes `more=true|false` (true: budget used up and today's cap has room, so the workflow starts
the next run).

Without `--bucket-url`, dlt reads `DESTINATION__FILESYSTEM__BUCKET_URL`. GCS auth: ADC locally, WIF in CI.
"""

import argparse
import json
import logging
import os

from .api import HttpJobsucheApi, JobsucheApi
from .catalog import run_check, run_daily, run_plan
from .details import run_details
from .pipeline import filesystem_destination, run_delta

MODES = {"delta": run_delta, "plan": run_plan, "daily": run_daily, "check": run_check}


def main(argv: list[str] | None = None, api: JobsucheApi | None = None) -> None:
    parser = argparse.ArgumentParser(prog="jobsuche")
    parser.add_argument("mode", choices=[*MODES, "details"])
    parser.add_argument("--bucket-url", help="e.g. gs://sprungjob-prod or file:///tmp/jobsuche")
    parser.add_argument("--budget", type=int, default=5_000, help="max detail requests for mode `details`")
    parser.add_argument("--daily-cap", type=int, default=None,
                        help="max detail requests per UTC day across runs, mode `details`")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    api = api or HttpJobsucheApi()
    if args.mode == "details":
        result = run_details(api, filesystem_destination(args.bucket_url), args.budget, daily_cap=args.daily_cap)
        info = result and result.info
        _output(f"more={'true' if result and result.more else 'false'}")
    else:
        info = MODES[args.mode](api, filesystem_destination(args.bucket_url))
    if args.mode == "check":
        _output(f"missed_days={','.join(info['missed_days'])}")
        info = json.dumps(info)
    else:
        _output(f"loaded={'false' if info is None else 'true'}")  # daily: None = today's run already done
    print(info)


def _output(line: str) -> None:
    """Append a step output for GitHub Actions; no-op outside a workflow."""
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(line + "\n")


if __name__ == "__main__":
    main()
