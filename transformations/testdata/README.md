# testdata/

## raw/ — synthetic copy of the raw layer (issue #45)

`raw/jobsuche_raw/` is a local copy of `gs://sprungjob-prod/jobsuche_raw/` (`jobs`, `fetches`, `runs`,
`cells`, `_dlt_loads`), so the dbt models can be built and tested without GCP, BA or a BigQuery token.
The repo is public: **synthetic data only, never real BA rows.**

It is made by the real pipeline (`data/jobsuche`) against the fake API (`data/tests/fake_api.py`,
two simulated days), so layout and schema match production by construction. It is not committed;
`make fixture` (in `transformations/`) rebuilds it:

    make fixture

Check it against what the models expect (`check_fixture.py`: layout, declared columns and types,
>= 2 load days, Jobs seen on several / first-only / last-only days, synthetic titles):

    uv run --no-project --with duckdb==2.0.1 --with pyyaml python testdata/check_fixture.py testdata/raw/jobsuche_raw

`data/tests/test_make_raw_fixture.py` runs the builder and the check together (part of `uv run pytest` in `data/`).
