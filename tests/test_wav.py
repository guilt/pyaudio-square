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


@pytest.mark.parametrize("filename,expected", TRACKS)
def test_checked_in_wav_files_are_mono_16bit_pcm(filename, expected):
    wav = wave.open(os.path.join(WAV_DIR, filename), "rb")
    try:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 44100
        assert wav.getnframes() > 0
    finally:
        wav.close()


@pytest.mark.parametrize("filename,expected", TRACKS)
def test_decode_wav_pipeline(filename, expected):
    path = os.path.join(WAV_DIR, filename)
    pcm = read_wav(path)
    assert isinstance(pcm, bytes)
    assert decode_swipe(pcm) == expected
    assert decode_wav(path) == expected


@pytest.mark.parametrize("filename,expected", TRACKS)
def test_cli_decodes_wav_file(filename, expected, capsys):
    assert cli.main(["--wav", os.path.join(WAV_DIR, filename)]) == 0
    captured = capsys.readouterr()
    assert captured.out == expected + "\n"
    assert captured.err == ""


def test_decode_wav_rejects_stereo_recording(tmp_path, capsys):
    path = str(tmp_path / "stereo.wav")
    wav = wave.open(path, "wb")
    try:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(44100)
        wav.writeframes(b"\x00\x00\x00\x00" * 4)
    finally:
        wav.close()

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
