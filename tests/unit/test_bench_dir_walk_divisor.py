"""Regression test: bench/dir_walk.py divides each arm by the files that arm visited.

build() orphans half the locks, so the tree holds FILES locks but only FILES // 2
data files. The walk arms visit the data files; the sweep arms visit the locks.
main() used to pass the default n=FILES to both, so the walk's us/file was half the
true per-file cost and the banner claimed twice the data files on disk (#1040).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bench"))

import dir_walk  # noqa: E402  # ty: ignore[unresolved-import]


def test_walk_arms_divide_by_data_files_and_sweep_arms_by_locks(monkeypatch, capsys):
    monkeypatch.setattr(dir_walk, "FILES", 200)
    seen: dict[str, int] = {}

    def fake_per_file_us(work, root, n=dir_walk.FILES):
        seen[work.__name__] = n
        return 1.0

    monkeypatch.setattr(dir_walk, "per_file_us", fake_per_file_us)
    monkeypatch.setattr(dir_walk, "per_call_us", lambda work, n=200_000: 1.0)

    dir_walk.main()

    out = capsys.readouterr().out
    assert "100 data files + 200 lock sidecars" in out
    for name in (
        "readdir_only",
        "path_stat",
        "direntry_stat",
        "os_stat_path",
        "os_stat_dir_fd",
    ):
        assert seen[name] == 100, f"{name} divided by {seen[name]}, not the 100 data files"
    for name in ("sweep_as_written", "sweep_os_stat", "sweep_os_access"):
        assert seen[name] == 200, f"{name} divided by {seen[name]}, not the 200 locks"
