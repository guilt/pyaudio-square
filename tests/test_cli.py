import pytest

from pyaudio_square import __version__, cli
from pyaudio_square.reader import DecodeError


def test_build_parser_defaults():
    args = cli.build_parser().parse_args([])
    assert args.verbose is False
    assert args.wav is None


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["--version"])
    assert excinfo.value.code == 0
    assert capsys.readouterr().out.strip() == "pyaudio-square " + __version__


def test_main_prints_decoded_swipe(monkeypatch, capsys):
    seen = {}

    def fake_get_swipe(verbose=False):
        seen["verbose"] = verbose
        return b"audio"

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", lambda data: ";4111?")

    assert cli.main([]) == 0
    captured = capsys.readouterr()
    assert captured.out == ";4111?\n"
    assert captured.err == ""
    assert seen["verbose"] is False


def test_main_forwards_verbose_flag(monkeypatch):
    seen = {}

    def fake_get_swipe(verbose=False):
        seen["verbose"] = verbose
        return b"audio"

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", lambda data: ";4111?")

    assert cli.main(["-v"]) == 0
    assert seen["verbose"] is True


def test_main_reports_decode_error(monkeypatch, capsys):
    monkeypatch.setattr(cli, "get_swipe", lambda verbose=False: b"audio")

    def bad_decode(data):
        raise DecodeError("Bad LRC")

    monkeypatch.setattr(cli, "decode_swipe", bad_decode)

    assert cli.main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "Bad LRC\n"
