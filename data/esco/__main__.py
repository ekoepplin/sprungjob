"""CLI: `uv run python -m esco --version v1.2.1 [--bucket-url URL] [--pause S]`.

Crawls the ESCO skills pillar (German labels) for one version and loads it to `esco_raw` (#184).
Exits 1 when the crawl is incomplete (nothing but the run row is loaded), so the workflow turns red.
Without `--bucket-url`, dlt reads `DESTINATION__FILESYSTEM__BUCKET_URL`. GCS auth: ADC locally, WIF in CI.
"""

import argparse
import json
import logging
import sys

from .api import Api, UrllibApi
from .pipeline import filesystem_destination, run_esco


def main(argv: list[str] | None = None, api: Api | None = None) -> int:
    parser = argparse.ArgumentParser(prog="esco")
    parser.add_argument("--version", required=True, help="ESCO version, e.g. v1.2.1")
    parser.add_argument("--bucket-url", help="e.g. gs://sprungjob-prod or file:///tmp/esco")
    parser.add_argument("--pause", type=float, default=0.2, help="seconds before each request")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    info = run_esco(api or UrllibApi(pause=args.pause), args.version, filesystem_destination(args.bucket_url))
    print(json.dumps(info))
    return 0 if info["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())
