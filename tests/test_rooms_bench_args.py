"""The early room cap and the benchmark must use the same argument."""

import json
import subprocess
import sys
from pathlib import Path


def test_last_room_count_sets_the_import_time_cap():
    script = Path(__file__).resolve().parents[1] / "bench" / "rooms.py"
    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--rooms",
            "2",
            "--rooms=5",
            "--deep=1",
            "--depth=1",
            "--limits=1",
            "--reps=1",
            "--json",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["meta"]["rooms"] == 5
