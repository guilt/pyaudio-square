import hashlib
import os
import shutil

from tests.support import TRACKS, WAV_DIR
from tests.tools import check_wavs, fetch_irl_samples


def copy_fixture(tmp_path, index=0):
    filename = TRACKS[index][0]
    path = str(tmp_path / filename)
    shutil.copy(os.path.join(WAV_DIR, filename), path)
    return path, TRACKS[index][2]


def test_check_wavs_reports_success(tmp_path, capsys):
    path, expected = copy_fixture(tmp_path)
    assert check_wavs.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "OK" in out
    assert expected in out
    assert "1/1 WAV files decoded" in out


def test_check_wavs_reports_failure_and_exit_code(tmp_path, capsys):
    copy_fixture(tmp_path)
    bad = tmp_path / "broken.wav"
    bad.write_bytes(b"not a wav")
    assert check_wavs.main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "OK" in out
    assert "FAIL" in out
    assert "1/2 WAV files decoded" in out


def test_check_wavs_honors_track_option(tmp_path, capsys):
    path, _ = copy_fixture(tmp_path, index=0)  # Track 1 fixture
    assert check_wavs.main([path, "--track", "1"]) == 0
    capsys.readouterr()
    assert check_wavs.main([path, "--track", "2"]) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out
    assert "0/1 WAV files decoded" in out


def test_check_wavs_with_no_wavs_returns_2(tmp_path, capsys):
    assert check_wavs.main([str(tmp_path)]) == 2
    assert "No WAV files found" in capsys.readouterr().err


def test_fetch_clean_removes_only_corpus_files(tmp_path, capsys):
    outdir = tmp_path / "corpus"
    outdir.mkdir()
    (outdir / "README.md").write_text("keep")
    (outdir / "unrelated.wav").write_text("keep")
    (outdir / "mm-track1.wav").write_text("remove")
    (outdir / "SOURCES.txt").write_text("remove")

    assert fetch_irl_samples.main(["--clean", "--outdir", str(outdir)]) == 0
    assert not (outdir / "mm-track1.wav").exists()
    assert not (outdir / "SOURCES.txt").exists()
    assert (outdir / "README.md").exists()
    assert (outdir / "unrelated.wav").exists()
    out = capsys.readouterr().out
    assert "removed" in out

    assert fetch_irl_samples.main(["--clean", "--outdir", str(outdir)]) == 0
    assert "nothing to remove" in capsys.readouterr().out


def test_fetch_downloads_and_verifies_checksum(monkeypatch, tmp_path, capsys):
    payload = b"RIFF-fake-wav-data"
    url = "http://example.test/sample.wav"
    digest = hashlib.sha256(payload).hexdigest()
    monkeypatch.setattr(
        fetch_irl_samples,
        "SAMPLES",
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

    monkeypatch.setattr(fetch_irl_samples, "urlopen", fake_urlopen)
    outdir = tmp_path / "corpus"

    assert fetch_irl_samples.main(["--outdir", str(outdir)]) == 0
    assert (outdir / "sample.wav").read_bytes() == payload
    sources = (outdir / "SOURCES.txt").read_text()
    assert url in sources
    assert digest in sources
    assert "test sample note" in sources
    assert calls == [(url, 30)]

    # Existing file is reused unless --force is given.
    assert fetch_irl_samples.main(["--outdir", str(outdir)]) == 0
    assert "exists" in capsys.readouterr().out
    assert len(calls) == 1

    assert fetch_irl_samples.main(["--outdir", str(outdir), "--force"]) == 0
    assert len(calls) == 2


def test_fetch_rejects_checksum_mismatch(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        fetch_irl_samples,
        "SAMPLES",
        [("bad.wav", "http://example.test/bad.wav", "0" * 64, "bad")],
    )

    class FakeResponse:
        def read(self):
            return b"unexpected"

        def close(self):
            pass

    monkeypatch.setattr(fetch_irl_samples, "urlopen", lambda target, timeout=30: FakeResponse())
    outdir = tmp_path / "corpus"

    assert fetch_irl_samples.main(["--outdir", str(outdir)]) == 1
    assert not (outdir / "bad.wav").exists()
    assert "checksum mismatch" in capsys.readouterr().err


def test_fetch_reports_download_errors(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        fetch_irl_samples,
        "SAMPLES",
        [("bad.wav", "http://example.test/bad.wav", "0" * 64, "bad")],
    )

    def offline(target, timeout=30):
        raise OSError("offline")

    monkeypatch.setattr(fetch_irl_samples, "urlopen", offline)
    outdir = tmp_path / "corpus"

    assert fetch_irl_samples.main(["--outdir", str(outdir)]) == 1
    assert "offline" in capsys.readouterr().err
