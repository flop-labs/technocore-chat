"""The early room cap and the benchmark must use the same argument."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "bench" / "rooms.py"


def run_bench(*args: str, cap: str = "1") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args, "--limits=1", "--reps=1", "--json"],
        env={**os.environ, "CHAT_MAX_ROOMS": cap},
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize(
    "room_args",
    [
        ["--rooms", "2", "--rooms=5"],
        ["--rooms=5", "--rooms=2", "--room=5"],
        ["--rooms", "2", "--room=5"],
        ["--rooms=2", "--room", "5"],
    ],
)
def test_last_room_count_sets_the_import_time_cap(room_args):
    result = run_bench(*room_args, "--deep=1", "--depth=1")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["meta"]["rooms"] == 5


def test_omitted_options_use_store_defaults():
    result = run_bench("--deep=0", cap="3")
    assert result.returncode == 0, result.stderr
    meta = json.loads(result.stdout)["meta"]
    assert meta["rooms"] == 3
    assert meta["depth"] == meta["window_messages"]


def test_invalid_room_count_is_a_usage_error():
    result = run_bench("--rooms=invalid")
    assert result.returncode == 2
    assert "--rooms" in result.stderr
    assert "Traceback" not in result.stderr
