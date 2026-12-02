"""The bench CLIs refuse a count that cannot produce the row they print.

A zero or negative count is a typo, and it used to end in a statistics traceback
(`no median for empty data`, a `quantiles` failure, a `max()` over no workers) or,
for `--preload 0`, a FileNotFoundError from stat-ing a room file no append had
created yet. The refusal belongs at the argument parser: exit code 2, a usage
message naming the flag, no traceback — and the smallest counts that can still
produce a row keep working.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def run(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "bench" / script), *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=120,
    )


@pytest.mark.parametrize(
    "args",
    [
        ["--n", "0"],
        ["--n", "1"],  # one point has no p90
        ["--threads", "0"],
        ["--per-thread", "0"],
        ["--threads", "1", "--per-thread", "1"],
        ["--preload", "-1"],
        ["--warm", "-1"],
    ],
)
def test_append_refuses_a_count_with_no_row_to_print(args: list[str]) -> None:
    out = run("append.py", *args)
    assert out.returncode == 2, out.stdout + out.stderr
    assert "Traceback" not in out.stderr
    assert "error" in out.stderr


@pytest.mark.parametrize(
    "args",
    [
        ["--procs", "0"],
        ["--threads", "0"],
        ["--writes", "0"],
        ["--rounds", "0"],
        ["--burst", "-1"],
    ],
)
def test_counters_refuses_a_count_with_no_round_to_run(args: list[str]) -> None:
    out = run("counters.py", *args)
    assert out.returncode == 2, out.stdout + out.stderr
    assert "Traceback" not in out.stderr
    assert "error" in out.stderr


def test_append_measures_a_room_with_no_preload() -> None:
    """`--preload 0` is a legitimate cold-room measurement; the room file simply
    does not exist until the first measured append creates it."""
    out = run(
        "append.py",
        "--preload",
        "0",
        "--warm",
        "0",
        "--n",
        "2",
        "--threads",
        "1",
        "--per-thread",
        "2",
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "room  0.00 MB" in out.stdout
