"""CLI: `uv run python -m jobsuche delta [--bucket-url URL]`.

Without `--bucket-url`, dlt reads `DESTINATION__FILESYSTEM__BUCKET_URL`. GCS auth: ADC locally, WIF in CI.
"""

import argparse
import logging

from .api import HttpJobsucheApi, JobsucheApi
from .pipeline import filesystem_destination, run_delta


def main(argv: list[str] | None = None, api: JobsucheApi | None = None) -> None:
    parser = argparse.ArgumentParser(prog="jobsuche")
    parser.add_argument("mode", choices=["delta"])
    parser.add_argument("--bucket-url", help="e.g. gs://sprungjob-prod or file:///tmp/jobsuche")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    info = run_delta(api or HttpJobsucheApi(), filesystem_destination(args.bucket_url))
    print(info)


if __name__ == "__main__":
    main()
