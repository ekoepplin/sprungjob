"""The fixture generator writes a raw layer that the acceptance check (issue #45) passes."""

import subprocess
import sys
from pathlib import Path

from tests.make_raw_fixture import make_raw_fixture

CHECK = Path(__file__).resolve().parents[2] / "transformations" / "testdata" / "check_fixture.py"


def test_fixture_passes_the_acceptance_check(tmp_path):
    raw = make_raw_fixture(tmp_path)
    result = subprocess.run([sys.executable, str(CHECK), str(raw)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr