"""CLI: `uv run python -m jobsuche {delta,plan,daily} [--bucket-url URL]`.

`plan` writes the next Catalog version; `daily` fetches the Delta + today's Slice of the newest Catalog.

Without `--bucket-url`, dlt reads `DESTINATION__FILESYSTEM__BUCKET_URL`. GCS auth: ADC locally, WIF in CI.
"""

import argparse
import logging

from .api import HttpJobsucheApi, JobsucheApi
from .catalog import run_daily, run_plan
from .pipeline import filesystem_destination, run_delta

MODES = {"delta": run_delta, "plan": run_plan, "daily": run_daily}


def main(argv: list[str] | None = None, api: JobsucheApi | None = None) -> None:
    parser = argparse.ArgumentParser(prog="jobsuche")
    parser.add_argument("mode", choices=list(MODES))
    parser.add_argument("--bucket-url", help="e.g. gs://sprungjob-prod or file:///tmp/jobsuche")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    info = MODES[args.mode](api or HttpJobsucheApi(), filesystem_destination(args.bucket_url))
    print(info)


if __name__ == "__main__":
    main()
