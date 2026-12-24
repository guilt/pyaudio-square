import pytest

from pyaudio_square import SwipeTimeout, __version__, cli
from pyaudio_square.reader import DecodeError


def test_build_parser_defaults():
    args = cli.build_parser().parse_args([])
    assert args.verbose is False
    assert args.wav is None
    assert args.timeout == cli.DEFAULT_TIMEOUT == 30.0
    assert args.retries == cli.DEFAULT_RETRIES == 3
    assert args.rate is None


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["--version"])
    assert excinfo.value.code == 0
    assert capsys.readouterr().out.strip() == "pyaudio-square " + __version__


def test_main_prints_decoded_swipe(monkeypatch, capsys):
    seen = {}

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        seen.update(verbose=verbose, rate=rate, timeout=timeout)
        return b"audio"

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", lambda data: ";4111?")

    assert cli.main([]) == 0
    captured = capsys.readouterr()
    assert captured.out == ";4111?\n"
    assert captured.err == ""
    assert seen["verbose"] is False
    assert seen["rate"] is None
    assert 0 < seen["timeout"] <= cli.DEFAULT_TIMEOUT


def test_main_forwards_verbose_and_rate_flags(monkeypatch):
    seen = {}

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        seen.update(verbose=verbose, rate=rate, timeout=timeout)
        return b"audio"

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", lambda data: ";4111?")

    assert cli.main(["-v", "--rate", "16000"]) == 0
    assert seen["verbose"] is True
    assert seen["rate"] == 16000


def test_main_timeout_zero_disables_deadline(monkeypatch):
    seen = {}

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        seen["timeout"] = timeout
        return b"audio"

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", lambda data: ";4111?")

    assert cli.main(["--timeout", "0"]) == 0
    assert seen["timeout"] is None


def test_main_reports_decode_error_without_retries(monkeypatch, capsys):
    calls = []

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        calls.append(timeout)
        return b"audio"

    def bad_decode(data):
        raise DecodeError("Bad LRC")

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", bad_decode)

    assert cli.main(["--retries", "0"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "Bad LRC\n"
    assert len(calls) == 1


def test_main_retries_decode_errors_then_succeeds(monkeypatch, capsys):
    attempts = {"count": 0}

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        attempts["count"] += 1
        return b"audio-%d" % attempts["count"]

    def flaky_decode(data):
        if data != b"audio-3":
            raise DecodeError("Bad LRC")
        return ";4111?"

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", flaky_decode)

    assert cli.main(["--retries", "3"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ";4111?\n"
    assert "decode failed (Bad LRC); retry 1/3" in captured.err
    assert "decode failed (Bad LRC); retry 2/3" in captured.err
    assert "retry 3/3" not in captured.err
    assert attempts["count"] == 3


def test_main_gives_up_after_retry_budget(monkeypatch, capsys):
    calls = []

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        calls.append(1)
        return b"audio"

    def bad_decode(data):
        raise DecodeError("Bad LRC")

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", bad_decode)

    assert cli.main(["--retries", "2"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "retry 1/2" in captured.err
    assert "retry 2/2" in captured.err
    assert captured.err.endswith("Bad LRC\n")
    assert len(calls) == 3


def test_main_reports_timeout_with_exit_code_124(monkeypatch, capsys):
    calls = []

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        calls.append(1)
        raise SwipeTimeout("timed out waiting for a swipe")

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)

    assert cli.main(["--retries", "5"]) == 124
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "timed out waiting for a swipe\n"
    assert len(calls) == 1


def test_main_overall_deadline_stops_before_retry(monkeypatch, capsys):
    times = iter([0.0, 0.0, 100.0])

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        return b"audio"

    def bad_decode(data):
        raise DecodeError("Bad LRC")

    monkeypatch.setattr(cli.time, "monotonic", lambda: next(times))
    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)
    monkeypatch.setattr(cli, "decode_swipe", bad_decode)

    assert cli.main(["--timeout", "30", "--retries", "5"]) == 124
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "retry 1/5" in captured.err
    assert captured.err.endswith("timed out waiting for a swipe\n")


def test_main_reports_device_error_without_retry(monkeypatch, capsys):
    calls = []

    def fake_get_swipe(verbose=False, rate=None, timeout=None):
        calls.append(1)
        raise OSError("Invalid sample rate")

    monkeypatch.setattr(cli, "get_swipe", fake_get_swipe)

    assert cli.main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "Invalid sample rate\n"
    assert len(calls) == 1


@pytest.mark.parametrize("argv", [["--timeout", "-1"], ["--retries", "-1"], ["--rate", "0"]])
def test_invalid_numeric_flags_exit_with_usage_error(argv):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(argv)
    assert excinfo.value.code == 2
