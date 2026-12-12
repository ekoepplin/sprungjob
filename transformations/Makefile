# transformations/ — dbt on BigQuery over the Jobsuche raw parquet (gs://sprungjob-prod/jobsuche_raw/)
# Layout follows the dwh-on-a-lake blueprint (transformation folder + Makefile); the models come from
# the validated prototype (docs/sources/jobsuche-dbt-prototype, 2026-12-02) and docs/sources/jobsuche.md §12.
#
# Auth: `dev` target uses oauth (local: `gcloud auth application-default login`). The `container` target
# takes a short-lived token from the Mac or CI (WIF) via BQ_ACCESS_TOKEN. No key files, ever.

DBT ?= uv run dbt --profiles-dir .
.PHONY: help install deps parse build test docs fixture clean

help:
	@grep -E '^[a-z-]+:.*$$' $(MAKEFILE_LIST) | awk -F':.*# ' '{printf "  \033[36m%-8s\033[0m %s\n", $$1, $$2}'

install:           # install dbt into the (container) venv
	uv sync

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

fixture:          # synthetic raw layer on local disk (fake API, no GCP) -> testdata/raw/jobsuche_raw/
	cd ../data && uv run python -m tests.make_raw_fixture ../transformations/testdata/raw

clean:
	rm -rf target logs dbt_packages
