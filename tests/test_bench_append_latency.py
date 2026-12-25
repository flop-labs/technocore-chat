"""An empirical p90 cannot exceed the slowest append in its arm."""

import sys


def test_short_run_percentiles(monkeypatch, capsys):
    monkeypatch.setenv("CHAT_FSYNC", "0")
    from bench import append

    monkeypatch.setattr(sys, "argv", ["append.py", "--preload", "1", "--n", "2"])
    monkeypatch.setattr(append, "_single", lambda *args: [10.0, 20.0])
    monkeypatch.setattr(append, "_contended", lambda *args: ([30.0, 40.0], 100.0))

    append.main()

    row = " ".join(capsys.readouterr().out.split())
    assert "single p50 15.0us p90 19.0us" in row
    assert "thread p50 35.0us p90 39.0us" in row
