import struct
import sys
import types

import pytest

from pyaudio_square import (
    CHANNELS,
    RATE,
    DecodeError,
    SwipeData,
    SwipeTimeout,
    alnum_chr,
    bcd_chr,
    decode_swipe,
    get_bcd_chars,
    get_bits,
    get_bytes,
    get_peaks,
    get_samples,
    get_swipe,
    get_track1_chars,
)


def encode_char(char):
    value = ord(char) - 48
    bits = [(value >> i) & 1 for i in range(4)]
    parity = 1 ^ (sum(bits) & 1)
    return bits + [parity]


def encode_track(payload):
    data = [encode_char(char) for char in ";" + payload + "?"]
    lrc = list(data[0])
    for byte in data[1:]:
        for i in range(len(lrc) - 1):
            lrc[i] = (lrc[i] + byte[i]) % 2
    lrc[-1] = sum(lrc[:-1], 1) % 2
    return data + [lrc]


def encode_track1_char(char):
    value = ord(char) - 32
    bits = [(value >> i) & 1 for i in range(6)]
    parity = 1 ^ (sum(bits) & 1)
    return bits + [parity]


def encode_track1(payload):
    data = [encode_track1_char(char) for char in "%" + payload + "?"]
    lrc = [0, 0, 0, 0, 0, 0, 0]
    for byte in data:
        for i in range(6):
            lrc[i] ^= byte[i]
    lrc[6] = 1 ^ (sum(lrc[:6]) & 1)
    return data + [lrc]


def audio_chunk(amplitude, samples=800):
    values = [amplitude, -amplitude] * (samples // 2)
    return struct.pack("<%dh" % samples, *values)


def install_fake_pyaudio(monkeypatch, chunks, reject_rates=(), errors=None, on_read=None):
    calls = {
        "reads": 0,
        "read_frames": [],
        "open_calls": [],
        "open_kwargs": None,
        "cleanup": [],
    }
    payloads = iter(chunks)

    class FakeStream:
        def read(self, frames):
            calls["reads"] += 1
            calls["read_frames"].append(frames)
            chunk = next(payloads)
            if on_read is not None:
                on_read(calls["reads"])
            return chunk

        def stop_stream(self):
            calls["cleanup"].append("stop_stream")

        def close(self):
            calls["cleanup"].append("stream.close")

    class FakeAudio:
        def open(self, **kwargs):
            calls["open_calls"].append(kwargs)
            if kwargs["rate"] in reject_rates:
                raise OSError("Invalid sample rate")
            if errors and kwargs["rate"] in errors:
                raise errors[kwargs["rate"]]
            calls["open_kwargs"] = kwargs
            return FakeStream()

        def terminate(self):
            calls["cleanup"].append("audio.terminate")

    fake_pyaudio = types.SimpleNamespace(PyAudio=FakeAudio, paInt16=8)
    monkeypatch.setitem(sys.modules, "pyaudio", fake_pyaudio)
    return calls


def test_bcd_chr_maps_nibbles_to_bcd_characters():
    assert bcd_chr([0, 0, 0, 0, 1]) == "0"
    assert bcd_chr([1, 0, 0, 0, 1]) == "1"
    assert bcd_chr([1, 0, 1, 0, 0]) == "5"
    assert bcd_chr(encode_char(";")) == ";"
    assert bcd_chr(encode_char("=")) == "="
    assert bcd_chr(encode_char("?")) == "?"


def test_get_bcd_chars_decodes_track_payload():
    payload = "4111111111111111=2512101000000000000"
    assert "".join(get_bcd_chars(encode_track(payload))) == payload


def test_get_bcd_chars_accepts_reversed_stream():
    payload = "4111111111111111=2512101000000000000"
    reversed_stream = [byte[::-1] for byte in reversed(encode_track(payload))]
    assert "".join(get_bcd_chars(reversed_stream)) == payload


def test_get_bcd_chars_does_not_mutate_input_bytes():
    track = encode_track("4111111111111111=2512101000000000000")
    first_before = list(track[0])
    assert "".join(get_bcd_chars(track)) == "4111111111111111=2512101000000000000"
    assert track[0] == first_before


def test_get_bcd_chars_rejects_empty_stream():
    with pytest.raises(DecodeError, match="No Start Sentinel"):
        list(get_bcd_chars([]))


def test_get_bcd_chars_rejects_missing_start_sentinel():
    with pytest.raises(DecodeError, match="No Start Sentinel"):
        list(get_bcd_chars([encode_char("A"), encode_char("?")]))


def test_get_bcd_chars_rejects_missing_end_sentinel():
    with pytest.raises(DecodeError, match="No End Sentinel"):
        list(get_bcd_chars([encode_char(";"), encode_char("1"), encode_char("2")]))


def test_get_bcd_chars_rejects_bad_lrc():
    track = encode_track("4111111111111111")
    track[-1][0] ^= 1
    with pytest.raises(DecodeError, match="Bad LRC"):
        list(get_bcd_chars(track))


def test_get_bytes_packs_odd_parity_five_bit_bytes():
    encoded = [encode_char(";"), encode_char("4"), encode_char("?")]
    bits = [0, 0, 0] + [bit for byte in encoded for bit in byte]
    assert list(get_bytes(bits)) == encoded


def test_get_bytes_stops_on_even_parity_and_short_tail():
    first = encode_char(";")
    assert list(get_bytes(first + [1, 1, 0, 0, 0] + first)) == [first]
    assert list(get_bytes(first + [0, 1])) == [first]
    assert list(get_bytes([])) == []
    assert list(get_bytes([0, 0, 0])) == []
    assert list(get_bytes([1], width=0)) == []


def test_get_bits_outputs_clock_zeroes():
    peaks = [1, 2, 3, 4, 5, 100, 100, 100, 100]
    assert list(get_bits(peaks)) == [0, 0]


def test_get_bits_marks_short_peak_as_one():
    peaks = [1, 2, 3, 4, 5, 100, 100, 100, 100, 20, 80, 80, 80, 80, 80]
    bits = list(get_bits(peaks))
    assert bits[:5] == [0, 0, 0, 0, 1]
    assert set(bits) <= {0, 1}


def test_get_bits_handles_empty_input():
    assert list(get_bits([])) == []


def test_get_bits_handles_fewer_than_four_clock_peaks():
    assert list(get_bits([1, 2, 3, 4, 5, 100])) == []
    assert list(get_bits([1, 2, 3, 4, 5, 100, 100, 100])) == [0]


def test_get_samples_unpacks_signed_sixteen_bit_samples():
    data = struct.pack("<4h", 100, -200, 300, -400)
    assert get_samples(data) == [100, -200, 300, -400]
    assert get_samples(b"") == []
    assert get_samples(b"\x01\x02\x03\x04\x05\x06") == [0x0201, 0x0403, 0x0605]


def test_as_int16_samples_falls_back_to_array_without_memoryview_cast(monkeypatch):
    from pyaudio_square import reader

    real_hasattr = hasattr

    def fake_hasattr(obj, name):
        if name == "cast":
            return False
        return real_hasattr(obj, name)

    monkeypatch.setattr(reader, "hasattr", fake_hasattr, raising=False)
    data = struct.pack("<3h", 100, -200, 300) + b"\x01"
    samples = reader._as_int16_samples(data)
    assert list(samples) == [100, -200, 300]
    assert list(reader._as_int16_samples(b"")) == []


def test_invalid_sample_rate_error_detection():
    from pyaudio_square import reader

    assert reader._is_invalid_sample_rate(OSError("Invalid sample rate"))
    assert reader._is_invalid_sample_rate(OSError(-9997, "Invalid sample rate"))
    assert not reader._is_invalid_sample_rate(OSError("Invalid input device"))


def test_close_capture_swallows_cleanup_errors_and_always_terminates():
    from pyaudio_square import reader

    calls = []

    class BadStream:
        def stop_stream(self):
            calls.append("stop")
            raise OSError("stop failed")

        def close(self):
            calls.append("close")
            raise OSError("close failed")

    class BadAudio:
        def terminate(self):
            calls.append("terminate")
            raise OSError("terminate failed")

    reader._close_capture(BadStream(), BadAudio())
    reader._close_capture(None, None)
    assert calls == ["stop", "close", "terminate"]


def test_get_peaks_finds_alternating_peaks():
    waveform = [0] * 600 + [10000] * 100 + [-10000] * 100 + [10000] * 100 + [-10000] * 100
    data = struct.pack("<%dh" % len(waveform), *waveform)
    peaks = list(get_peaks(data))
    assert peaks
    assert all(peak > 0 for peak in peaks)
    assert all(isinstance(peak, int) for peak in peaks)


def test_get_peaks_handles_empty_and_flat_data():
    assert list(get_peaks(b"")) == []
    assert list(get_peaks(b"\x00" * 2000)) == []


def test_get_peaks_uses_rate_for_threshold_window():
    # 8 kHz waveform: the legacy 500-sample window would span too much time.
    waveform = [0] * 100 + [10000] * 40 + [-10000] * 40 + [10000] * 40 + [-10000] * 40
    data = struct.pack("<%dh" % len(waveform), *waveform)
    assert list(get_peaks(data, rate=8000))
    assert list(get_peaks(SwipeData(data, 8000)))


def test_decode_swipe_composes_decoder_stages(monkeypatch):
    from pyaudio_square import reader

    calls = []

    def fake_peaks(data, rate=None):
        calls.append(("peaks", data, rate))
        return iter(["peak-1", "peak-2"])

    def fake_bits(peaks, skip=5):
        calls.append(("bits", list(peaks), skip))
        return ["bits"]

    def fake_bytes(bits, width=5, strict=False):
        calls.append(("bytes", bits, width, strict))
        return ["bytes"]

    def fake_bcd(data):
        calls.append(("bcd", data))
        return iter(";4111?")

    monkeypatch.setattr(reader, "get_peaks", fake_peaks)
    monkeypatch.setattr(reader, "get_bits", fake_bits)
    monkeypatch.setattr(reader, "get_bytes", fake_bytes)
    monkeypatch.setattr(reader, "get_bcd_chars", fake_bcd)

    assert decode_swipe(b"audio") == ";4111?"
    assert decode_swipe(SwipeData(b"audio", 8000)) == ";4111?"
    assert decode_swipe(b"audio", rate=16000) == ";4111?"
    assert calls == [
        ("peaks", b"audio", 44100),
        ("bits", ["peak-1", "peak-2"], 5),
        ("bytes", ["bits"], 5, True),
        ("bcd", ["bytes"]),
        ("peaks", b"audio", 8000),
        ("bits", ["peak-1", "peak-2"], 5),
        ("bytes", ["bits"], 5, True),
        ("bcd", ["bytes"]),
        ("peaks", b"audio", 16000),
        ("bits", ["peak-1", "peak-2"], 5),
        ("bytes", ["bits"], 5, True),
        ("bcd", ["bytes"]),
    ]


def test_decode_swipe_track1_composes_stages(monkeypatch):
    from pyaudio_square import reader

    calls = []

    def fake_peaks(data, rate=None):
        calls.append(("peaks", data, rate))
        return iter(["peak-1", "peak-2"])

    def fake_bits(peaks, skip=5):
        calls.append(("bits", list(peaks), skip))
        return ["bits"]

    def fake_bytes(bits, width=5, strict=False):
        calls.append(("bytes", bits, width, strict))
        return ["groups"]

    def fake_track1(data):
        calls.append(("track1", data))
        return iter("%TRACK1?")

    monkeypatch.setattr(reader, "get_peaks", fake_peaks)
    monkeypatch.setattr(reader, "get_bits", fake_bits)
    monkeypatch.setattr(reader, "get_bytes", fake_bytes)
    monkeypatch.setattr(reader, "get_track1_chars", fake_track1)

    assert decode_swipe(b"audio", track=1) == "%TRACK1?"
    assert calls == [
        ("peaks", b"audio", 44100),
        ("bits", ["peak-1", "peak-2"], 5),
        ("bytes", ["bits"], 7, True),
        ("track1", ["groups"]),
    ]


def test_get_swipe_reads_and_trims_one_swipe(monkeypatch):
    low = audio_chunk(50)
    loud = audio_chunk(1000)
    tail = audio_chunk(20)
    calls = install_fake_pyaudio(monkeypatch, [low, low, low, low, loud, loud, tail])

    result = get_swipe()

    assert isinstance(result, SwipeData)
    assert result == low[-320:] + loud + loud + tail[:320]
    assert result.rate == RATE
    assert calls["reads"] == 7
    assert calls["read_frames"] == [800] * 7
    assert calls["open_calls"] == [
        {
            "format": 8,
            "channels": CHANNELS,
            "rate": RATE,
            "input": True,
            "frames_per_buffer": 800,
        }
    ]
    assert calls["cleanup"] == ["stop_stream", "stream.close", "audio.terminate"]


def test_get_swipe_verbose_logs_to_stderr(monkeypatch, capsys):
    chunks = [audio_chunk(50)] * 4 + [audio_chunk(1000)] * 2 + [audio_chunk(20)]
    install_fake_pyaudio(monkeypatch, chunks)

    result = get_swipe(verbose=True)
    captured = capsys.readouterr()

    assert len(result) == 3840
    assert result
    assert "*" in captured.err
    assert captured.out == ""


def test_get_swipe_falls_back_to_next_supported_rate(monkeypatch, capsys):
    chunk_samples = 4410  # 0.1 s at 44.1 kHz
    low = audio_chunk(50, chunk_samples)
    loud = audio_chunk(1000, chunk_samples)
    tail = audio_chunk(20, chunk_samples)
    calls = install_fake_pyaudio(
        monkeypatch,
        [low, low, low, low, loud, loud, tail],
        reject_rates={8000, 16000},
    )

    result = get_swipe(verbose=True)

    assert result.rate == 44100
    assert [call["rate"] for call in calls["open_calls"]] == [8000, 16000, 44100]
    assert calls["read_frames"] == [4410] * 7
    err = capsys.readouterr().err
    assert "sample rate 8000 not supported" in err
    assert "sample rate 16000 not supported" in err


def test_get_swipe_explicit_rate_is_not_auto_fallback(monkeypatch):
    calls = install_fake_pyaudio(monkeypatch, [], reject_rates={44100})

    with pytest.raises(OSError, match="Invalid sample rate"):
        get_swipe(rate=44100)

    assert [call["rate"] for call in calls["open_calls"]] == [44100]
    assert calls["reads"] == 0
    assert calls["cleanup"] == ["audio.terminate"]


def test_get_swipe_rejects_non_positive_rate(monkeypatch):
    calls = install_fake_pyaudio(monkeypatch, [])
    with pytest.raises(ValueError, match="sample rate must be positive"):
        get_swipe(rate=0)
    assert calls["cleanup"] == ["audio.terminate"]


def test_get_swipe_device_error_does_not_fall_back(monkeypatch):
    calls = install_fake_pyaudio(
        monkeypatch,
        [],
        errors={8000: OSError("[Errno -9996] Invalid input device")},
    )
    with pytest.raises(OSError, match="Invalid input device"):
        get_swipe()
    assert [call["rate"] for call in calls["open_calls"]] == [8000]
    assert calls["cleanup"] == ["audio.terminate"]


def test_get_swipe_times_out_before_first_read(monkeypatch):
    from pyaudio_square import reader

    calls = install_fake_pyaudio(monkeypatch, [audio_chunk(50)])
    times = [0.0, 2.0]
    monkeypatch.setattr(reader, "_clock", lambda: times.pop(0))

    with pytest.raises(SwipeTimeout, match="timed out waiting for a swipe"):
        get_swipe(timeout=1.0)

    assert calls["reads"] == 0
    assert calls["cleanup"] == ["stop_stream", "stream.close", "audio.terminate"]


def test_get_swipe_times_out_while_collecting_chunks(monkeypatch):
    from pyaudio_square import reader

    clock = [0.0]

    def advance_after_fifth_read(read_count):
        if read_count == 5:
            clock[0] = 2.0

    chunks = [audio_chunk(50)] * 4 + [audio_chunk(1000)] * 2 + [audio_chunk(20)]
    calls = install_fake_pyaudio(monkeypatch, chunks, on_read=advance_after_fifth_read)
    monkeypatch.setattr(reader, "_clock", lambda: clock[0])

    with pytest.raises(SwipeTimeout, match="timed out waiting for a swipe"):
        get_swipe(timeout=1.0)

    assert calls["reads"] == 5


def test_swipe_timeout_has_expected_exception_hierarchy():
    assert issubclass(SwipeTimeout, Exception)
    assert not issubclass(SwipeTimeout, DecodeError)


def test_get_swipe_requires_pyaudio_when_called(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyaudio", None)
    with pytest.raises(ModuleNotFoundError):
        get_swipe()


def test_alnum_chr_maps_track1_characters():
    assert alnum_chr(encode_track1_char(" ")) == " "
    assert alnum_chr(encode_track1_char("%")) == "%"
    assert alnum_chr(encode_track1_char("A")) == "A"
    assert alnum_chr(encode_track1_char("^")) == "^"
    assert alnum_chr(encode_track1_char("?")) == "?"


def test_get_track1_chars_decodes_payload():
    payload = "B4111111111111111^VISA/TEST^29121010000000000000"
    assert "".join(get_track1_chars(encode_track1(payload))) == payload


def test_get_track1_chars_accepts_reversed_stream():
    payload = "B4111111111111111^VISA/TEST^29121010000000000000"
    reversed_stream = [byte[::-1] for byte in reversed(encode_track1(payload))]
    assert "".join(get_track1_chars(reversed_stream)) == payload


def test_get_track1_chars_does_not_mutate_input_bytes():
    track = encode_track1("B4111111111111111^VISA/TEST^29121010000000000000")
    first_before = list(track[0])
    assert "".join(get_track1_chars(track)) == "B4111111111111111^VISA/TEST^29121010000000000000"
    assert track[0] == first_before


def test_get_track1_chars_rejects_invalid_streams():
    with pytest.raises(DecodeError, match="No Start Sentinel"):
        list(get_track1_chars([]))
    with pytest.raises(DecodeError, match="No Start Sentinel"):
        list(get_track1_chars([encode_track1_char("A"), encode_track1_char("?")]))
    with pytest.raises(DecodeError, match="No End Sentinel"):
        list(get_track1_chars([encode_track1_char("%"), encode_track1_char("A")]))
    track = encode_track1("B4111111111111111")
    track[-1][0] ^= 1
    with pytest.raises(DecodeError, match="Bad LRC"):
        list(get_track1_chars(track))


def test_get_bytes_strict_parity_raises_but_ignores_zero_tail():
    first = encode_char(";")
    with pytest.raises(DecodeError, match="Bad Parity"):
        list(get_bytes(first + [1, 1, 0, 0, 0], strict=True))
    assert list(get_bytes(first + [0, 0, 0, 0, 0], strict=True)) == [first]


def test_get_bits_accepts_custom_skip():
    assert list(get_bits([100] * 6, skip=0)) == [0, 0, 0, 0]
    assert list(get_bits([100] * 6, skip=2)) == [0, 0]
    assert list(get_bits([100] * 6, skip=10)) == []


def test_normalize_track():
    from pyaudio_square.reader import _normalize_track

    assert _normalize_track(None) == (2, 1)
    assert _normalize_track("auto") == (2, 1)
    assert _normalize_track("1") == (1,)
    assert _normalize_track(2) == (2,)
    assert _normalize_track(3) == (3,)
    for bad in (0, 4, "9", "x"):
        with pytest.raises(ValueError, match="unsupported track"):
            _normalize_track(bad)


def test_decode_swipe_rejects_unsupported_track():
    with pytest.raises(ValueError, match="unsupported track"):
        decode_swipe(b"audio", track=9)


def test_decode_swipe_reports_no_peaks():
    with pytest.raises(DecodeError, match="No Peaks Detected"):
        decode_swipe(b"\x00" * 2000, rate=8000)


def test_reverse_samples_reverses_16bit_order():
    from pyaudio_square.reader import _reverse_samples

    pcm = struct.pack("<3h", 1, -2, 3)
    assert _reverse_samples(pcm) == struct.pack("<3h", 3, -2, 1)
    assert _reverse_samples(pcm + b"\x7f") == struct.pack("<3h", 3, -2, 1)
