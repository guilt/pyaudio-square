import struct
import sys
import types

import pytest

from pyaudio_square import (
    CHANNELS,
    CHUNK,
    FORMAT,
    RATE,
    DecodeError,
    bcd_chr,
    decode_swipe,
    get_bcd_chars,
    get_bits,
    get_bytes,
    get_peaks,
    get_samples,
    get_swipe,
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


def audio_chunk(amplitude, samples=5000):
    values = [amplitude, -amplitude] * (samples // 2)
    return struct.pack("<%dh" % samples, *values)


def install_fake_pyaudio(monkeypatch, chunks):
    calls = {"reads": 0, "open_kwargs": None}
    payloads = iter(chunks)

    class FakeStream:
        def read(self, frames):
            calls["reads"] += 1
            assert frames == 10000
            return next(payloads)

    class FakeAudio:
        def open(self, **kwargs):
            calls["open_kwargs"] = kwargs
            return FakeStream()

    monkeypatch.setitem(sys.modules, "pyaudio", types.SimpleNamespace(PyAudio=FakeAudio))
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


def test_get_samples_unpacks_signed_sixteen_bit_samples():
    data = struct.pack("<4h", 100, -200, 300, -400)
    assert get_samples(data) == [100, -200, 300, -400]
    assert get_samples(b"") == []
    assert get_samples(b"\x01\x02\x03\x04\x05\x06") == [0x0201, 0x0403, 0x0605]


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


def test_decode_swipe_composes_decoder_stages(monkeypatch):
    from pyaudio_square import reader

    calls = []

    def fake_peaks(data):
        calls.append(("peaks", data))
        return ["peaks"]

    def fake_bits(peaks):
        calls.append(("bits", peaks))
        return ["bits"]

    def fake_bytes(bits):
        calls.append(("bytes", bits))
        return ["bytes"]

    def fake_bcd(data):
        calls.append(("bcd", data))
        return iter(";4111?")

    monkeypatch.setattr(reader, "get_peaks", fake_peaks)
    monkeypatch.setattr(reader, "get_bits", fake_bits)
    monkeypatch.setattr(reader, "get_bytes", fake_bytes)
    monkeypatch.setattr(reader, "get_bcd_chars", fake_bcd)

    assert decode_swipe(b"audio") == ";4111?"
    assert calls == [
        ("peaks", b"audio"),
        ("bits", ["peaks"]),
        ("bytes", ["bits"]),
        ("bcd", ["bytes"]),
    ]


def test_get_swipe_reads_and_trims_one_swipe(monkeypatch):
    low = audio_chunk(50)
    loud = audio_chunk(1000)
    tail = audio_chunk(20)
    calls = install_fake_pyaudio(monkeypatch, [low, low, low, low, loud, loud, tail])

    result = get_swipe()

    assert result == low[-2000:] + loud + loud + tail[:2000]
    assert calls["reads"] == 7
    assert calls["open_kwargs"] == {
        "format": FORMAT,
        "channels": CHANNELS,
        "rate": RATE,
        "input": True,
        "frames_per_buffer": CHUNK,
    }


def test_get_swipe_verbose_logs_to_stderr(monkeypatch, capsys):
    chunks = [audio_chunk(50)] * 4 + [audio_chunk(1000)] * 2 + [audio_chunk(20)]
    install_fake_pyaudio(monkeypatch, chunks)

    result = get_swipe(verbose=True)
    captured = capsys.readouterr()

    assert len(result) == 24000
    assert result
    assert "*" in captured.err
    assert captured.out == ""


def test_get_swipe_requires_pyaudio_when_called(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyaudio", None)
    with pytest.raises(ModuleNotFoundError):
        get_swipe()
