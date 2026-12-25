"""A benchmark row must name the workload the worker actually ran."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "bench" / "counters.py"


def benchmark(*args):
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--procs=1",
            "--threads=1",
            "--writes=2",
            "--rounds=1",
            *args,
        ],
        text=True,
        capture_output=True,
        timeout=30,
    )


@pytest.mark.parametrize(
    "arms,mixes,flag",
    [
        ("none,batchde", "lobby", "--arms"),
        ("batched", "lobby,mixde", "--mixes"),
        ("everyNaN", "mixed", "--arms"),
        (",", "spread", "--arms"),
        ("none", "", "--mixes"),
    ],
)
def test_invalid_selection_fails_before_any_round(arms, mixes, flag):
    result = benchmark("--arms", arms, "--mixes", mixes)
    assert result.returncode == 2, result.stdout
    assert flag in result.stderr
    assert not result.stdout


def test_optional_counter_arms_still_run():
    result = benchmark("--arms", "deferred,every50", "--mixes", "mixed")
    assert result.returncode == 0, result.stderr
    assert "--- mixed" in result.stdout
    assert result.stdout.count("exact in 1/1") == 2
    assert "deferred" in result.stdout and "every50" in result.stdout
