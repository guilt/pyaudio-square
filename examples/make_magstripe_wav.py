#!/usr/bin/env python
"""Generate synthetic Square Card Reader Track 2 WAV files.

The reader output is Aiken biphase (F2F): every bit cell has a transition at
its start, a 0 has one long half-cycle, and a 1 has two short half-cycles.
These files use clearly fake test tracks and are meant for demos and for
checking the decoder without a card reader attached.

Works on Python 2.7+ and Python 3.
"""

from __future__ import print_function

import argparse
import os
import struct
import sys
import wave

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from pyaudio_square import decode_swipe  # noqa: E402

SAMPLE_RATE = 8000
REFERENCE_RATE = 44100
REFERENCE_HALF_BIT = 37
HALF_BIT_SECONDS = REFERENCE_HALF_BIT / float(REFERENCE_RATE)
HALF_BIT_SAMPLES = max(1, int(round(SAMPLE_RATE * HALF_BIT_SECONDS)))
AMPLITUDE = 12000
LEAD_IN_SAMPLES = 600
TRAILING_SILENCE_SAMPLES = 600
LEADING_ZERO_BITS = 12
TRAILING_ZERO_BITS = 12

# Fake test tracks only; no real card data.
TRACKS = [
    ("track2_visa_test", "4111111111111111=2912101000000000000"),
    ("track2_mastercard_test", "5555555555554444=3005121345678901"),
]


def encode_char(char):
    """Encode one BCD character as four LSB-first data bits plus odd parity."""
    value = ord(char) - 48
    if value < 0 or value > 15:
        raise ValueError("character is not BCD encodable: %r" % (char,))
    bits = [(value >> i) & 1 for i in range(4)]
    parity = 1 ^ (sum(bits) & 1)
    return bits + [parity]


def track_to_bits(track):
    """Encode a Track 2 payload (without sentinels) into LRC-protected bits."""
    data = [encode_char(char) for char in ";" + track + "?"]
    lrc = [0, 0, 0, 0, 0]
    for byte in data:
        for i in range(4):
            lrc[i] ^= byte[i]
    lrc[4] = 1 ^ (sum(lrc[:4]) & 1)
    return [bit for byte in data + [lrc] for bit in byte]


def render_bits(
    pcm_bits,
    half_bit=HALF_BIT_SAMPLES,
    amplitude=AMPLITUDE,
    lead_in=LEAD_IN_SAMPLES,
    trailing_silence=TRAILING_SILENCE_SAMPLES,
):
    """Render a bit sequence as a continuous F2F square wave (int16 LE bytes)."""
    if half_bit < 1:
        raise ValueError("half_bit must be at least 1 sample")
    if amplitude < 1 or amplitude > 32767:
        raise ValueError("amplitude must be between 1 and 32767")

    samples = [0] * lead_in
    level = amplitude
    long_run = half_bit * 2
    short_run = half_bit

    for bit in pcm_bits:
        if bit:
            samples.extend([level] * short_run)
            level = -level
            samples.extend([level] * short_run)
            level = -level
        else:
            samples.extend([level] * long_run)
            level = -level

    samples.extend([0] * trailing_silence)
    return struct.pack("<%dh" % len(samples), *samples)


def track_to_pcm(track, rate=SAMPLE_RATE, half_bit=None, amplitude=AMPLITUDE):
    """Encode a test track into raw mono 16-bit PCM bytes for ``rate``."""
    if half_bit is None:
        half_bit = max(1, int(round(rate * HALF_BIT_SECONDS)))
    bits = [0] * LEADING_ZERO_BITS + track_to_bits(track) + [0] * TRAILING_ZERO_BITS
    return render_bits(bits, half_bit=half_bit, amplitude=amplitude)


def write_wav(path, pcm, sample_rate=SAMPLE_RATE):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    wav = wave.open(path, "wb")
    try:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)
    finally:
        wav.close()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate synthetic Square Card Reader F2F WAV files.",
    )
    parser.add_argument(
        "--outdir",
        default=os.path.join("examples", "wav"),
        help="directory for generated WAV files (default: examples/wav)",
    )
    parser.add_argument(
        "--rate",
        type=int,
        default=SAMPLE_RATE,
        help="WAV sample rate in Hz (default: %d)" % SAMPLE_RATE,
    )
    parser.add_argument(
        "--half-bit",
        type=int,
        default=None,
        help="samples in one short half-cycle (default: derived from --rate)",
    )
    parser.add_argument(
        "--amplitude",
        type=int,
        default=AMPLITUDE,
        help="square-wave amplitude, 1-32767 (default: %d)" % AMPLITUDE,
    )
    args = parser.parse_args(argv)

    failed = False
    for name, track in TRACKS:
        path = os.path.join(args.outdir, name + ".wav")
        pcm = track_to_pcm(track, rate=args.rate, half_bit=args.half_bit, amplitude=args.amplitude)
        write_wav(path, pcm, sample_rate=args.rate)
        decoded = decode_swipe(pcm, rate=args.rate)
        if decoded != track:
            print("MISMATCH %s: expected %s, got %s" % (path, track, decoded), file=sys.stderr)
            failed = True
        else:
            print("%s  %s" % (path, decoded))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
