"""The compression benchmark should report each advertised codec."""


def test_streamed_zstd_row(monkeypatch, capsys):
    from bench import compression

    # Exercise multiple chunks and a partial final one without timing a full corpus.
    monkeypatch.setattr(compression, "corpus", lambda: b"ab" * (compression.CHUNK + 1))
    compression.main()
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("zstd-3 ") for line in lines)
