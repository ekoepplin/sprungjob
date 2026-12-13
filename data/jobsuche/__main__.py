"""CLI: `uv run python -m jobsuche {delta,plan,daily} [--bucket-url URL]`.

`plan` writes the next Catalog version; `daily` fetches the Delta + the next Slice of the newest Catalog (at most
once per UTC day); `check` lists missed days and writes them to $GITHUB_OUTPUT (`missed_days=YYYY-MM-DD,...`).

Without `--bucket-url`, dlt reads `DESTINATION__FILESYSTEM__BUCKET_URL`. GCS auth: ADC locally, WIF in CI.
"""

import argparse
import json
import logging
import os

from .api import HttpJobsucheApi, JobsucheApi
from .catalog import run_check, run_daily, run_plan
from .pipeline import filesystem_destination, run_delta

MODES = {"delta": run_delta, "plan": run_plan, "daily": run_daily, "check": run_check}


def main(argv: list[str] | None = None, api: JobsucheApi | None = None) -> None:
    parser = argparse.ArgumentParser(prog="jobsuche")
    parser.add_argument("mode", choices=list(MODES))
    parser.add_argument("--bucket-url", help="e.g. gs://sprungjob-prod or file:///tmp/jobsuche")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    info = MODES[args.mode](api or HttpJobsucheApi(), filesystem_destination(args.bucket_url))
    if args.mode == "check":
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"missed_days={','.join(info['missed_days'])}\n")
        info = json.dumps(info)
    print(info)


if __name__ == "__main__":
    main()
