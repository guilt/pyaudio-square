import importlib.util
import os
import wave

import pytest

from pyaudio_square import cli, decode_swipe, decode_wav, read_wav

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WAV_DIR = os.path.join(REPO_ROOT, "examples", "wav")
TRACKS = [
    ("track2_visa_test.wav", "4111111111111111=2912101000000000000"),
    ("track2_mastercard_test.wav", "5555555555554444=3005121345678901"),
]


def load_generator():
    path = os.path.join(REPO_ROOT, "examples", "make_magstripe_wav.py")
    spec = importlib.util.spec_from_file_location("make_magstripe_wav", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_wav(path, rate=8000, channels=1, width=2, frames=b"\x00\x00" * 8):
    wav = wave.open(path, "wb")
    try:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        wav.writeframes(frames)
    finally:
        wav.close()


@pytest.mark.parametrize("filename,expected", TRACKS)
def test_checked_in_wav_files_are_mono_16bit_pcm(filename, expected):
    wav = wave.open(os.path.join(WAV_DIR, filename), "rb")
    try:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 8000
        assert wav.getnframes() > 0
    finally:
        wav.close()


@pytest.mark.parametrize("filename,expected", TRACKS)
def test_decode_wav_pipeline(filename, expected):
    path = os.path.join(WAV_DIR, filename)
    pcm = read_wav(path)
    assert isinstance(pcm, bytes)
    assert decode_swipe(pcm, rate=8000) == expected
    assert decode_wav(path) == expected


@pytest.mark.parametrize("filename,expected", TRACKS)
def test_cli_decodes_wav_file(filename, expected, capsys):
    assert cli.main(["--wav", os.path.join(WAV_DIR, filename)]) == 0
    captured = capsys.readouterr()
    assert captured.out == expected + "\n"
    assert captured.err == ""


def test_decode_wav_passes_header_rate_to_decoder(monkeypatch, tmp_path):
    import pyaudio_square.wav as wav_module

    path = str(tmp_path / "custom-rate.wav")
    write_wav(path, rate=16000)
    seen = {}

    def fake_decode(data, rate=None):
        seen["rate"] = rate
        seen["data"] = data
        return "ok"

    monkeypatch.setattr(wav_module, "decode_swipe", fake_decode)

    assert decode_wav(path) == "ok"
    assert seen["rate"] == 16000
    assert seen["data"] == b"\x00\x00" * 8


@pytest.mark.parametrize("rate", [8000, 11025, 16000, 22050, 44100, 48000])
def test_generator_round_trips_across_sample_rates(rate):
    gen = load_generator()
    for _, expected in TRACKS:
        pcm = gen.track_to_pcm(expected, rate=rate)
        assert decode_swipe(pcm, rate=rate) == expected


def test_generator_cli_custom_rate(tmp_path):
    gen = load_generator()
    outdir = str(tmp_path / "wavs")
    assert gen.main(["--rate", "16000", "--outdir", outdir]) == 0
    assert decode_wav(os.path.join(outdir, "track2_visa_test.wav")) == TRACKS[0][1]


def test_decode_wav_rejects_stereo_recording(tmp_path, capsys):
    path = str(tmp_path / "stereo.wav")
    write_wav(path, channels=2, frames=b"\x00\x00\x00\x00" * 4)

    with pytest.raises(ValueError, match="mono 16-bit PCM"):
        decode_wav(path)

    assert cli.main(["--wav", path]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "mono 16-bit PCM" in captured.err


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
