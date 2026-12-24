import os
import wave

import pytest

from pyaudio_square import DecodeError, cli, decode_swipe, decode_wav, read_wav
from tests.support import TRACKS, WAV_DIR, build_frames, write_wav


@pytest.mark.parametrize("filename,track_number,expected", TRACKS)
def test_checked_in_wav_files_are_mono_16bit_pcm(filename, track_number, expected):
    wav = wave.open(os.path.join(WAV_DIR, filename), "rb")
    try:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 8000
        assert wav.getnframes() > 0
    finally:
        wav.close()


@pytest.mark.parametrize("filename,track_number,expected", TRACKS)
def test_decode_wav_pipeline(filename, track_number, expected):
    path = os.path.join(WAV_DIR, filename)
    pcm = read_wav(path)
    assert isinstance(pcm, bytes)
    assert decode_swipe(pcm, rate=8000) == expected
    assert decode_swipe(pcm, rate=8000, track=track_number) == expected
    assert decode_wav(path) == expected
    assert decode_wav(path, track=track_number) == expected
    if track_number == 1:
        with pytest.raises(DecodeError):
            decode_wav(path, track=2)
    else:
        with pytest.raises(DecodeError):
            decode_wav(path, track=1)


@pytest.mark.parametrize("filename,track_number,expected", TRACKS)
def test_cli_decodes_wav_file(filename, track_number, expected, capsys):
    path = os.path.join(WAV_DIR, filename)
    assert cli.main(["--wav", path]) == 0
    captured = capsys.readouterr()
    assert captured.out == expected + "\n"
    assert captured.err == ""

    assert cli.main(["--wav", path, "--track", str(track_number)]) == 0
    captured = capsys.readouterr()
    assert captured.out == expected + "\n"
    assert captured.err == ""


def test_cli_wav_wrong_track_reports_decode_error(capsys):
    path = os.path.join(WAV_DIR, "track1_visa_test.wav")
    assert cli.main(["--wav", path, "--track", "2"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err


def test_decode_wav_passes_header_rate_and_track_to_decoder(monkeypatch, tmp_path):
    import pyaudio_square.wav as wav_module

    path = str(tmp_path / "custom-rate.wav")
    write_wav(path, rate=16000)
    seen = {}

    def fake_decode(data, rate=None, track="auto"):
        seen["rate"] = rate
        seen["track"] = track
        seen["data"] = data
        return "ok"

    monkeypatch.setattr(wav_module, "decode_swipe", fake_decode)

    assert decode_wav(path, track=2) == "ok"
    assert seen["rate"] == 16000
    assert seen["track"] == 2
    assert seen["data"] == b"\x00\x00" * 8


@pytest.mark.parametrize("width", [1, 2, 3, 4])
@pytest.mark.parametrize("channels", [1, 2])
def test_decode_wav_supports_pcm_widths_and_stereo(wav_gen, tmp_path, width, channels):
    payload = TRACKS[2][2]
    pcm = wav_gen.track_to_pcm(payload, track_number=2)
    path = str(tmp_path / ("w%d-c%d.wav" % (width, channels)))
    frames = build_frames(pcm, width, channels)
    write_wav(path, rate=8000, channels=channels, width=width, frames=frames)

    assert decode_wav(path) == payload
    assert cli.main(["--wav", path]) == 0


def test_decode_wav_rejects_more_than_two_channels(tmp_path, capsys):
    path = str(tmp_path / "three-channel.wav")
    write_wav(path, channels=3, frames=b"\x00\x00" * 12)

    with pytest.raises(ValueError, match="mono or stereo"):
        decode_wav(path)

    assert cli.main(["--wav", path]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "mono or stereo" in captured.err


def test_cli_reports_invalid_wav(tmp_path, capsys):
    path = tmp_path / "not-a.wav"
    path.write_bytes(b"not a riff wave file")

    with pytest.raises(wave.Error):
        decode_wav(str(path))

    assert cli.main(["--wav", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err


def test_cli_reports_missing_wav(tmp_path, capsys):
    path = str(tmp_path / "missing.wav")

    assert cli.main(["--wav", path]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err


def test_read_wav_rejects_unsupported_sample_width(monkeypatch):
    import pyaudio_square.wav as wav_module

    class FakeWav:
        def getnchannels(self):
            return 1

        def getsampwidth(self):
            return 5

        def getframerate(self):
            return 8000

        def getcomptype(self):
            return "NONE"

        def close(self):
            pass

    monkeypatch.setattr(wav_module.wave, "open", lambda *args, **kwargs: FakeWav())
    with pytest.raises(ValueError, match="unsupported WAV sample width: 5 bytes"):
        read_wav("fake.wav")


def test_read_wav_rejects_compressed_wav(monkeypatch):
    import pyaudio_square.wav as wav_module

    class FakeWav:
        def getnchannels(self):
            return 1

        def getsampwidth(self):
            return 2

        def getframerate(self):
            return 8000

        def getcomptype(self):
            return "G.711"

        def close(self):
            pass

    monkeypatch.setattr(wav_module.wave, "open", lambda *args, **kwargs: FakeWav())
    with pytest.raises(ValueError, match="uncompressed PCM WAV"):
        read_wav("fake.wav")
