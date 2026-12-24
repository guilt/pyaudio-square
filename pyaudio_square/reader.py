"""Decode magnetic-stripe card swipes captured from a Square Card Reader.

The reader emits a square-wave audio signal on the microphone input. These
helpers find the signal peaks, turn peak intervals into bits, pack the bits
into odd-parity BCD bytes, and decode the resulting track string.
"""

from __future__ import print_function

import audioop
import sys
import time
from collections import deque

# 8 kHz is the lowest standard rate that reliably decodes the F2F signal
# (~600 bit/s); higher rates are used automatically when a device rejects it.
RATE = 8000
FALLBACK_RATES = (16000, 44100, 48000, 96000, 32000, 22050, 11025)
CHANNELS = 1
SAMPLE_WIDTH = 2

READ_SECONDS = 0.1
TRIM_WINDOW_SECONDS = 0.03
TRIM_STEP_SECONDS = 0.01

# The peak detector's initial threshold always covered 500 frames at 44.1 kHz.
THRESHOLD_WINDOW_SECONDS = 500.0 / 44100.0
LEGACY_DECODE_RATE = 44100

THRESHOLD_FACTOR = 3.5
FIRST_PEAK_FACTOR = 0.8
SECOND_PEAK_FACTOR = 0.5

_clock = getattr(time, "monotonic", time.time)


class SwipeData(bytes):
    """Raw mono 16-bit PCM bytes tagged with the rate used to capture them."""

    def __new__(cls, data, rate):
        obj = bytes.__new__(cls, data)
        obj.rate = rate
        return obj


def _get_chunk(src, bias, frames):
    audio_data = src.read(frames)
    data = audioop.bias(audio_data, SAMPLE_WIDTH, bias)
    return data, audioop.maxpp(data, SAMPLE_WIDTH)


def _open_stream(pyaudio, rate, verbose):
    candidates = [rate] if rate is not None else [RATE] + list(FALLBACK_RATES)
    last_error = None
    audio = pyaudio.PyAudio()

    for candidate in candidates:
        if candidate <= 0:
            raise ValueError("sample rate must be positive")
        frames_per_buffer = max(1, int(candidate * READ_SECONDS))
        try:
            stream = audio.open(
                format=pyaudio.paInt16,
                channels=CHANNELS,
                rate=candidate,
                input=True,
                frames_per_buffer=frames_per_buffer,
            )
        except (IOError, OSError) as error:
            last_error = error
            if verbose:
                print("sample rate %d not supported: %s" % (candidate, error), file=sys.stderr)
            continue
        return stream, candidate

    raise last_error


def get_swipe(verbose=False, rate=None, timeout=None):
    """Listen on the default audio input and return SwipeData for one swipe.

    Blocks until a swipe is captured. ``pyaudio`` is imported lazily so the
    decoding helpers can be imported without PortAudio installed. When
    ``verbose`` is true, audio-level diagnostics are written to stderr.

    With ``rate`` omitted, capture starts at 8000 Hz and falls back through
    common device rates. ``timeout`` is an optional limit in seconds; zero or
    ``None`` waits indefinitely. A timeout raises :class:`SwipeTimeout`.
    """
    import pyaudio

    if verbose:

        def log(*args):
            print(*args, file=sys.stderr)
    else:

        def log(*args):
            pass

    stream, chosen_rate = _open_stream(pyaudio, rate, verbose)
    read_frames = max(1, int(chosen_rate * READ_SECONDS))
    window_bytes = max(SAMPLE_WIDTH, int(chosen_rate * TRIM_WINDOW_SECONDS) * SAMPLE_WIDTH)
    step_bytes = max(SAMPLE_WIDTH, int(chosen_rate * TRIM_STEP_SECONDS) * SAMPLE_WIDTH)
    deadline = None if not timeout or timeout <= 0 else _clock() + timeout

    def check_timeout():
        if deadline is not None and _clock() >= deadline:
            raise SwipeTimeout("timed out waiting for a swipe")

    baselines = deque([2**15] * 4)
    bias = 0
    old_data = b""

    while True:
        check_timeout()
        data, power = _get_chunk(stream, bias, read_frames)

        baseline = sum(baselines) / len(baselines) * THRESHOLD_FACTOR
        log(power, baseline, power / (baseline or 1))

        chunks = []
        while power > baseline:
            check_timeout()
            log(power, baseline, power / (baseline or 1), "*")
            chunks.append(data)
            data, power = _get_chunk(stream, bias, read_frames)

        if len(chunks) > 1:
            data = old_data + b"".join(chunks) + data
            while len(data) > window_bytes and audioop.maxpp(data[:window_bytes], SAMPLE_WIDTH) < baseline / 2:
                data = data[step_bytes:]
            while len(data) > window_bytes and audioop.maxpp(data[-window_bytes:], SAMPLE_WIDTH) < baseline / 2:
                data = data[:-step_bytes]

            result = audioop.bias(data, SAMPLE_WIDTH, -audioop.avg(data, SAMPLE_WIDTH))
            return SwipeData(result, chosen_rate)

        old_data = data

        bias = -audioop.avg(data, SAMPLE_WIDTH)

        baselines.popleft()
        baselines.append(power)


def get_samples(data, width=2):
    return [audioop.getsample(data, width, i) for i in range(len(data) // width)]


def get_peaks(data, rate=None):
    """Yield alternating peak distances from raw audio bytes.

    ``rate`` scales the initial peak-threshold window. If omitted, the rate
    carried by :class:`SwipeData` is used, falling back to the legacy 44.1 kHz
    assumption for plain bytes.
    """
    if rate is None:
        rate = getattr(data, "rate", LEGACY_DECODE_RATE)
    threshold_frames = max(1, int(round(rate * THRESHOLD_WINDOW_SECONDS)))
    peak_threshold = audioop.maxpp(data[: threshold_frames * SAMPLE_WIDTH], SAMPLE_WIDTH) * FIRST_PEAK_FACTOR

    samples = get_samples(data)
    if not samples:
        return

    i = 0
    old_i = 0
    sign = 1

    while i < len(samples):
        peak = 0
        while i < len(samples) and samples[i] * sign > peak_threshold:
            peak = max(samples[i] * sign, peak)
            i += 1

        if peak:
            if old_i:
                yield i - old_i
            old_i = i
            sign *= -1
            peak_threshold = peak * SECOND_PEAK_FACTOR

        i += 1


def get_bits(peaks):
    peaks = list(peaks)

    # Discard first 5 peaks
    peaks = peaks[5:]

    # Clock next 4 peaks (should be zeros)
    clocks = deque([p / 2.0 for p in peaks[:4]])

    i = 0
    while i < len(peaks) - 2:
        peak = peaks[i]

        if peak > 1.5 * sum(clocks, 0.0) / len(clocks):
            yield 0
            i += 1
            clocks.append(peak / 2)
        else:
            yield 1
            i += 2
            clocks.append(peak)
        clocks.popleft()


def get_bytes(bits, width=5):
    bits = list(bits)

    if not bits:
        return

    # Discard leading 0s
    while bits and bits[0] == 0:
        bits = bits[1:]

    while 1:
        byte, bits = bits[:width], bits[width:]
        if len(byte) < width or sum(byte) % 2 != 1:
            return
        yield byte


def bcd_chr(byte):
    return chr(int("".join(map(str, byte[-2::-1])), 2) + 48)


def get_bcd_chars(_bytes):
    _bytes = list(_bytes)

    if not _bytes:
        raise DecodeError("No Start Sentinel")

    if bcd_chr(_bytes[0]) != ";":
        # Try reversed
        _bytes = [byte[::-1] for byte in reversed(_bytes)]

    ibytes = iter(_bytes)
    start = next(ibytes)

    if bcd_chr(start) != ";":
        raise DecodeError("No Start Sentinel")

    lrc = start
    try:
        while True:
            byte = next(ibytes)
            char = bcd_chr(byte)

            for i in range(len(lrc) - 1):
                lrc[i] = (lrc[i] + byte[i]) % 2

            if char == "?":
                lrc[-1] = sum(lrc[:-1], 1) % 2
                real_lrc = next(ibytes)
                if real_lrc != lrc:
                    raise DecodeError("Bad LRC")
                return

            yield char

    except StopIteration:
        raise DecodeError("No End Sentinel")


def decode_swipe(data, rate=None):
    """Decode raw audio bytes from one swipe into the card's track string."""
    if rate is None:
        rate = getattr(data, "rate", LEGACY_DECODE_RATE)
    return "".join(get_bcd_chars(get_bytes(get_bits(get_peaks(data, rate=rate)))))


class DecodeError(Exception):
    pass


class SwipeTimeout(Exception):
    pass
