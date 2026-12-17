"""The CLI wires the seam to a destination; run here against the fake, never against BA."""

from pathlib import Path

from jobsuche.__main__ import main

from .fake_api import FakeJobsucheApi, make_stock


def test_delta_writes_to_the_given_bucket(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("DLT_DATA_DIR", str(tmp_path / "dlt"))  # keep dlt's pipeline state out of ~/.dlt
    main(["delta", "--bucket-url", (tmp_path / "bucket").as_uri()], api=FakeJobsucheApi(make_stock(n_delta=500)))
    assert list((tmp_path / "bucket" / "jobsuche_raw" / "jobs").glob("dt=*/*.parquet"))


def test_daily_reports_whether_it_loaded(tmp_path: Path, monkeypatch):
    """`loaded=true` after a daily run that wrote a load, `loaded=false` when today's run is already done
    (the workflow fires four times a day; dbt builds only after a real load, #43)."""
    from .fake_api import make_catalog_stock

    monkeypatch.setenv("DLT_DATA_DIR", str(tmp_path / "dlt"))
    out = tmp_path / "github_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    bucket = (tmp_path / "bucket").as_uri()
    api = FakeJobsucheApi(make_catalog_stock(n_normal=2_000, n_hard=0))
    main(["plan", "--bucket-url", bucket], api=api)
    main(["daily", "--bucket-url", bucket], api=api)
    main(["daily", "--bucket-url", bucket], api=api)
    assert out.read_text().splitlines() == ["loaded=true", "loaded=true", "loaded=false"]
