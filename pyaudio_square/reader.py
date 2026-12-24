"""Decode magnetic-stripe card swipes captured from a Square Card Reader.

The reader emits a square-wave audio signal on the microphone input. These
helpers find the signal peaks, turn peak intervals into bits, pack the bits
into odd-parity BCD bytes, and decode the resulting track string.
"""

from __future__ import print_function

import array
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


def _resolve_rate(data, rate):
    if rate is not None:
        return rate
    return getattr(data, "rate", LEGACY_DECODE_RATE)


def _as_int16_samples(data):
    """Return a compact indexable view over little-endian 16-bit samples."""
    usable = len(data) - (len(data) % SAMPLE_WIDTH)
    if not usable:
        return memoryview(b"").cast("h") if hasattr(memoryview, "cast") else array.array("h")
    if hasattr(memoryview, "cast"):
        return memoryview(data[:usable]).cast("h")
    samples = array.array("h")
    if hasattr(samples, "frombytes"):
        samples.frombytes(data[:usable])
    else:  # pragma: no cover - Python 2 array API
        samples.fromstring(data[:usable])
    return samples


def _is_invalid_sample_rate(error):
    if getattr(error, "errno", None) == -9997:
        return True
    text = str(error).lower()
    return "invalid sample rate" in text or "-9997" in text


def _terminate_audio(audio):
    if audio is not None:
        try:
            audio.terminate()
        except (IOError, OSError):
            pass


def _close_capture(stream, audio):
    if stream is not None:
        try:
            stream.stop_stream()
        except (IOError, OSError):
            pass
        try:
            stream.close()
        except (IOError, OSError):
            pass
    _terminate_audio(audio)


def _open_stream(pyaudio, rate, verbose):
    candidates = [rate] if rate is not None else [RATE] + list(FALLBACK_RATES)
    last_error = None
    audio = pyaudio.PyAudio()

    for candidate in candidates:
        if candidate <= 0:
            _terminate_audio(audio)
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
            if not _is_invalid_sample_rate(error):
                _terminate_audio(audio)
                raise
            last_error = error
            if verbose:
                print("sample rate %d not supported: %s" % (candidate, error), file=sys.stderr)
            continue
        return audio, stream, candidate

    _terminate_audio(audio)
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

    stream = None
    audio = None
    try:
        audio, stream, chosen_rate = _open_stream(pyaudio, rate, verbose)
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
                start = 0
                end = len(data)
                while (
                    end - start > window_bytes
                    and audioop.maxpp(data[start : start + window_bytes], SAMPLE_WIDTH) < baseline / 2
                ):
                    start += step_bytes
                while (
                    end - start > window_bytes
                    and audioop.maxpp(data[end - window_bytes : end], SAMPLE_WIDTH) < baseline / 2
                ):
                    end -= step_bytes
                data = data[start:end]

                result = audioop.bias(data, SAMPLE_WIDTH, -audioop.avg(data, SAMPLE_WIDTH))
                return SwipeData(result, chosen_rate)

            old_data = data

            bias = -audioop.avg(data, SAMPLE_WIDTH)

            baselines.popleft()
            baselines.append(power)
    finally:
        _close_capture(stream, audio)


def get_samples(data, width=2):
    return [audioop.getsample(data, width, i) for i in range(len(data) // width)]


def get_peaks(data, rate=None):
    """Yield alternating peak distances from raw audio bytes.

    ``rate`` scales the initial peak-threshold window. If omitted, the rate
    carried by :class:`SwipeData` is used, falling back to the legacy 44.1 kHz
    assumption for plain bytes.
    """
    rate = _resolve_rate(data, rate)
    threshold_frames = max(1, int(round(rate * THRESHOLD_WINDOW_SECONDS)))
    peak_threshold = audioop.maxpp(data[: threshold_frames * SAMPLE_WIDTH], SAMPLE_WIDTH) * FIRST_PEAK_FACTOR

    samples = _as_int16_samples(data)
    count = len(samples)
    if not count:
        return

    i = 0
    old_i = 0
    sign = 1
    threshold = peak_threshold

    while i < count:
        peak = 0
        while i < count:
            value = samples[i] * sign
            if value <= threshold:
                break
            if value > peak:
                peak = value
            i += 1

        if peak:
            if old_i:
                yield i - old_i
            old_i = i
            sign = -sign
            threshold = peak * SECOND_PEAK_FACTOR

        i += 1


def get_bits(peaks):
    """Yield bits from peak intervals, discarding sync peaks and tracking clocks."""
    intervals = iter(peaks)
    for _ in range(5):
        try:
            next(intervals)
        except StopIteration:
            return

    clocks = deque()
    pending = deque()
    for _ in range(4):
        try:
            peak = next(intervals)
        except StopIteration:
            break
        pending.append(peak)
        clocks.append(peak / 2.0)

    def fill(minimum):
        while len(pending) < minimum:
            try:
                pending.append(next(intervals))
            except StopIteration:
                return False
        return True

    while fill(3):
        peak = pending.popleft()
        if peak > 1.5 * sum(clocks, 0.0) / len(clocks):
            yield 0
            clocks.append(peak / 2.0)
        else:
            yield 1
            pending.popleft()
            clocks.append(peak)
        clocks.popleft()


def get_bytes(bits, width=5):
    """Yield odd-parity BCD byte groups from a bit stream, stripping leading 0s."""
    if width < 1:
        return
    pending = []
    started = False
    for bit in bits:
        if not started:
            if bit == 0:
                continue
            started = True
        pending.append(bit)
        if len(pending) == width:
            if sum(pending) % 2 != 1:
                return
            yield pending
            pending = []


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

    lrc = list(start)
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
    rate = _resolve_rate(data, rate)
    return "".join(get_bcd_chars(get_bytes(get_bits(get_peaks(data, rate=rate)))))


class DecodeError(Exception):
    pass


class SwipeTimeout(Exception):
    pass
