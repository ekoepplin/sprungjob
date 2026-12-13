# transformations/ — dbt v2 in a container: DuckDB dev target reads gs:// directly, BigQuery prod target
# over the Jobsuche raw parquet (gs://sprungjob-prod/jobsuche_raw/).
# Layout follows the dwh-on-a-lake blueprint (transformation folder + Makefile); the models come from
# the validated prototype (docs/sources/jobsuche-dbt-prototype, 2026-12-02) and docs/sources/jobsuche.md §12.
#
# Auth: `dev` target uses oauth (local: `gcloud auth application-default login`). The `container` target
# takes a short-lived token from the Mac or CI (WIF) via BQ_ACCESS_TOKEN. No key files, ever.
#
# Without Docker (e.g. inside the devcontainer): the repo is mounted at the Mac path, so the Mac's .venv/
# is visible but links to a macOS Python and fails ("bad interpreter"). Use a separate Linux venv:
#   uv venv .venv-linux --python 3.12 && source .venv-linux/bin/activate
#   uv pip install dbt==2.0.19 dbc==0.3.1 && dbc install duckdb    # same pins as the Dockerfile
# dev target needs GCS_TOKEN (mint on the Mac: gcloud auth print-access-token).

# dbt v2 runs in a container (see Dockerfile); the image is the one runtime for dev and CI.
IMAGE ?= sprungjob-dbt
DBT ?= docker run --rm -v $(CURDIR):/work -w /work -e BQ_ACCESS_TOKEN -e GCS_TOKEN $(IMAGE) dbt --profiles-dir .
.PHONY: help install deps parse build test docs clean

help:
	@grep -E '^[a-z-]+:.*$$' $(MAKEFILE_LIST) | awk -F':.*# ' '{printf "  \033[36m%-8s\033[0m %s\n", $$1, $$2}'

image:             # build the dbt v2 + DuckDB driver image (one runtime for local dev and CI)
	docker build -t $(IMAGE) .

deps:             # install dbt packages from packages.yml (pinned by package-lock.yml)
	$(DBT) deps

parse:            # parse the project, no connection needed
	$(DBT) parse

build:            # stage external tables + run all models (needs BigQuery access)
	$(DBT) run-operation stage_external_sources
	$(DBT) run

test:             # dbt tests
	$(DBT) test

docs:             # generate + serve the docs site
	$(DBT) docs generate
	$(DBT) docs serve

clean:
	rm -rf target logs dbt_packages
