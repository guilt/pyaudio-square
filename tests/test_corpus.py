import hashlib
import os

from tests import support


def test_fetch_downloads_and_verifies_checksum(monkeypatch, tmp_path, capsys):
    payload = b"RIFF-fake-wav-data"
    url = "http://example.test/sample.wav"
    digest = hashlib.sha256(payload).hexdigest()
    monkeypatch.setattr(
        support,
        "IRL_SAMPLES",
        [("sample.wav", url, digest, "test sample note")],
    )

    class FakeResponse:
        def __init__(self, data):
            self.data = data

        def read(self):
            return self.data

        def close(self):
            pass

    calls = []

    def fake_urlopen(target, timeout=30):
        calls.append((target, timeout))
        return FakeResponse(payload)

    monkeypatch.setattr(support, "urlopen", fake_urlopen)
    outdir = str(tmp_path / "corpus")

    assert support.fetch_irl_corpus(outdir) is True
    assert (tmp_path / "corpus" / "sample.wav").read_bytes() == payload
    sources = (tmp_path / "corpus" / "SOURCES.txt").read_text()
    assert url in sources
    assert digest in sources
    assert "test sample note" in sources
    assert calls == [(url, 30)]
    out = capsys.readouterr().out
    assert "fetch" in out
    assert "saved" in out

    # Existing file is reused unless force=True.
    assert support.fetch_irl_corpus(outdir) is True
    assert "exists" in capsys.readouterr().out
    assert len(calls) == 1

    assert support.fetch_irl_corpus(outdir, force=True) is True
    assert len(calls) == 2


def test_fetch_rejects_checksum_mismatch(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        support,
        "IRL_SAMPLES",
        [("bad.wav", "http://example.test/bad.wav", "0" * 64, "bad")],
    )

    class FakeResponse:
        def read(self):
            return b"unexpected"

        def close(self):
            pass

    monkeypatch.setattr(support, "urlopen", lambda target, timeout=30: FakeResponse())
    outdir = tmp_path / "corpus"

    assert support.fetch_irl_corpus(str(outdir)) is False
    assert not (outdir / "bad.wav").exists()
    assert "checksum mismatch" in capsys.readouterr().out


def test_fetch_reports_download_errors(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        support,
        "IRL_SAMPLES",
        [("bad.wav", "http://example.test/bad.wav", "0" * 64, "bad")],
    )

    def offline(target, timeout=30):
        raise OSError("offline")

    monkeypatch.setattr(support, "urlopen", offline)
    outdir = tmp_path / "corpus"

    assert support.fetch_irl_corpus(str(outdir)) is False
    assert "offline" in capsys.readouterr().out


def test_clean_removes_only_downloaded_corpus_files(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        support,
        "IRL_SAMPLES",
        [("mm-track1.wav", "u", "0" * 64, "note")],
    )
    outdir = tmp_path / "corpus"
    outdir.mkdir()
    (outdir / "README.md").write_text("keep")
    (outdir / "custom.wav").write_text("keep")
    (outdir / "mm-track1.wav").write_text("remove")
    (outdir / "SOURCES.txt").write_text("remove")

    assert support.clean_irl_corpus(str(outdir)) == 2
    assert not (outdir / "mm-track1.wav").exists()
    assert not (outdir / "SOURCES.txt").exists()
    assert (outdir / "README.md").exists()
    assert (outdir / "custom.wav").exists()
    out = capsys.readouterr().out
    assert "removed" in out

    assert support.clean_irl_corpus(str(outdir)) == 0
    assert "nothing to remove" in capsys.readouterr().out


def test_discover_irl_wavs_walks_nested_directories(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "one.wav").write_bytes(b"")
    (tmp_path / "two.WAV").write_bytes(b"")
    (tmp_path / "ignore.txt").write_text("x")
    found = support.discover_irl_wavs([str(tmp_path), str(tmp_path / "missing")])
    assert sorted(os.path.basename(path) for path in found) == ["one.wav", "two.WAV"]
