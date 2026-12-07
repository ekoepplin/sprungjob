"""The CLI wires the seam to a destination; run here against the fake, never against BA."""

from pathlib import Path

from jobsuche.__main__ import main

from .fake_api import FakeJobsucheApi, make_stock


def test_delta_writes_to_the_given_bucket(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("DLT_DATA_DIR", str(tmp_path / "dlt"))  # keep dlt's pipeline state out of ~/.dlt
    main(["delta", "--bucket-url", (tmp_path / "bucket").as_uri()], api=FakeJobsucheApi(make_stock(n_delta=500)))
    assert list((tmp_path / "bucket" / "jobsuche_raw" / "jobs").glob("dt=*/*.parquet"))
