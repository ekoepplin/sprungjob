# transformations/ — dbt v2 in a container: DuckDB dev target reads gs:// directly, BigQuery prod target
# over the Jobsuche raw parquet (gs://sprungjob-prod/jobsuche_raw/).
# Layout follows the dwh-on-a-lake blueprint (transformation folder + Makefile); the models come from
# the validated prototype (docs/sources/jobsuche-dbt-prototype, 2026-12-02) and docs/sources/jobsuche.md §12.
#
# Auth: `dev` target uses oauth (local: `gcloud auth application-default login`). The `container` target
# takes a short-lived token from the Mac or CI (WIF) via BQ_ACCESS_TOKEN. No key files, ever.
#
# Inside the devcontainer: `dbt` and `gcloud` come with the workbench image (.devcontainer/Dockerfile).
# Don't activate a venv (the Mac's .venv/ links to a macOS Python). Log in once, then call dbt directly;
# it mints GCS_TOKEN for the dev target itself:
#   gcloud auth application-default login --no-launch-browser
#   dbt run-operation create_raw_views --profiles-dir .   # once per .local/dev.duckdb: raw views over gs://
#   dbt build --profiles-dir .

# dbt v2 runs in a container (see Dockerfile); the image is the one runtime for dev and CI.
IMAGE ?= sprungjob-dbt
DBT ?= docker run --rm -v $(CURDIR):/work -w /work -e BQ_ACCESS_TOKEN -e GCS_TOKEN $(IMAGE) dbt --profiles-dir .
.PHONY: help install deps parse build test docs clean fixture-build fixture-contract-test lineage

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

fixture-build:    # offline build on the synthetic raw fixture: no GCP, no token (#95)
	cd ../data && uv run python -m tests.make_raw_fixture
	mkdir -p .local && rm -f .local/fixture.duckdb
	$(DBT) deps
	$(DBT) run-operation create_raw_views --target fixture --vars '{raw_root: testdata/raw}'
	$(DBT) build --target fixture --vars '{raw_root: testdata/raw, as_of: "2026-01-20"}' --static-analysis strict

lineage:          # column-level lineage on the fixture DB, offline; run fixture-build first
	$(DBT) compile --target fixture --vars '{raw_root: testdata/raw}' --static-analysis strict --generate-info-schema
	@echo "column lineage: target/info_schema/v1/dbt.column_lineage.parquet"

fixture-contract-test: # datacontract dbt test of jobs_current on the fixture DB; run fixture-build first (#90)
	docker run --rm -v $(CURDIR)/..:/work -w /work/transformations $(IMAGE) \
	  datacontract dbt test ../contracts/jobs_current.odcs.yaml --project-dir . --profiles-dir . --target fixture

test:             # dbt tests
	$(DBT) test

docs:             # generate + serve the docs site
	$(DBT) docs generate
	$(DBT) docs serve

clean:
	rm -rf target logs dbt_packages
