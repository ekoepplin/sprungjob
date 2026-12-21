"""CLI: `uv run python -m careers [--bucket-url URL] [--only ID,ID] [--pause S]`.

Fetches every enabled source in careers/sources.yml and loads one snapshot to `careers_raw` (#159).
Exits 1 when any source failed (after loading the others), so the workflow turns red and notifies.
Without `--bucket-url`, dlt reads `DESTINATION__FILESYSTEM__BUCKET_URL`. GCS auth: ADC locally, WIF in CI.
"""

import argparse
import json
import logging
import sys

from .http import Http, UrllibHttp
from .pipeline import filesystem_destination, run_careers
from .registry import load_sources


def main(argv: list[str] | None = None, http: Http | None = None) -> int:
    parser = argparse.ArgumentParser(prog="careers")
    parser.add_argument("--bucket-url", help="e.g. gs://sprungjob-prod or file:///tmp/careers")
    parser.add_argument("--only", help="comma-separated source ids (also runs disabled ones)")
    parser.add_argument("--pause", type=float, default=1.0, help="seconds before each request")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    only = set(args.only.split(",")) if args.only else None
    info = run_careers(http or UrllibHttp(pause=args.pause), load_sources(),
                       filesystem_destination(args.bucket_url), only=only)
    print(json.dumps(info))
    return 1 if info["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
