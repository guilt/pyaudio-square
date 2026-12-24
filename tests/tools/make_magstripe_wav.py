#!/usr/bin/env python
"""Generate synthetic magnetic-stripe F2F WAV files for testing.

The signal is Aiken biphase (F2F): every bit cell has a transition at its
start, a 0 has one long half-cycle, and a 1 has two short half-cycles.
Track 1 uses 7-bit alphanumeric characters (6 data bits + odd parity);
Tracks 2 and 3 use 5-bit BCD characters (4 data bits + odd parity). All tracks
end with an LRC character.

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

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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
# ISO 7811 specifies approximately 62 leading and at least 62 trailing zeros.
LEADING_ZERO_BITS = 62
TRAILING_ZERO_BITS = 62

# Fake test tracks only; no real card data.
# (filename stem, track number, payload without sentinels or LRC)
TRACKS = [
    ("track1_visa_test", 1, "B4111111111111111^VISA/TEST^29121010000000000000"),
    ("track1_mastercard_test", 1, "B5555555555554444^MC/CARD^3005121345678901"),
    ("track2_visa_test", 2, "4111111111111111=2912101000000000000"),
    ("track2_mastercard_test", 2, "5555555555554444=3005121345678901"),
    ("track3_test", 3, "0112345678901234=291210100000000000000000"),
]

# Extra synthetic, Luhn-valid PANs covering common card networks and PAN
# lengths (14-digit Diners, 15-digit AmEx, 16-digit others). These are made-up
# numbers for decoder tests only.
_EXTRA_FAKE_CARDS = [
    ("amex", "341234567890127", "AMEX"),
    ("discover", "6011123456789019", "DISCOVER"),
    ("rupay", "6070931234567897", "RUPAY"),
    ("unionpay", "6200001234567892", "UNIONPAY"),
    ("jcb", "3528123456789012", "JCB"),
    ("diners", "36123456789013", "DINERS"),
]
for _key, _pan, _label in _EXTRA_FAKE_CARDS:
    TRACKS.append(
        (
            "track1_%s_test" % _key,
            1,
            "B%s^%s/TEST^29121010000000000000" % (_pan, _label),
        )
    )
    TRACKS.append(("track2_%s_test" % _key, 2, "%s=2912101000000000000" % _pan))


def encode_char(char):
    """Encode one BCD character as four LSB-first data bits plus odd parity."""
    value = ord(char) - 48
    if value < 0 or value > 15:
        raise ValueError("character is not BCD encodable: %r" % (char,))
    bits = [(value >> i) & 1 for i in range(4)]
    parity = 1 ^ (sum(bits) & 1)
    return bits + [parity]


def encode_track1_char(char):
    """Encode one Track 1 character as six LSB-first data bits plus odd parity."""
    value = ord(char) - 32
    if value < 0 or value > 63:
        raise ValueError("character is not Track 1 encodable: %r" % (char,))
    bits = [(value >> i) & 1 for i in range(6)]
    parity = 1 ^ (sum(bits) & 1)
    return bits + [parity]


def bcd_track_to_bits(track):
    """Encode a Track 2/3 payload (without sentinels) into LRC-protected bits."""
    data = [encode_char(char) for char in ";" + track + "?"]
    lrc = [0, 0, 0, 0, 0]
    for byte in data:
        for i in range(4):
            lrc[i] ^= byte[i]
    lrc[4] = 1 ^ (sum(lrc[:4]) & 1)
    return [bit for byte in data + [lrc] for bit in byte]


def track1_to_bits(track):
    """Encode a Track 1 payload (without sentinels) into LRC-protected bits."""
    data = [encode_track1_char(char) for char in "%" + track + "?"]
    lrc = [0, 0, 0, 0, 0, 0, 0]
    for byte in data:
        for i in range(6):
            lrc[i] ^= byte[i]
    lrc[6] = 1 ^ (sum(lrc[:6]) & 1)
    return [bit for byte in data + [lrc] for bit in byte]


def track_to_bits(track, track_number=2):
    """Encode a payload according to its magstripe track number."""
    if track_number == 1:
        return track1_to_bits(track)
    if track_number in (2, 3):
        return bcd_track_to_bits(track)
    raise ValueError("unsupported track number: %r" % (track_number,))


def render_bits(
    pcm_bits,
    half_bit=HALF_BIT_SAMPLES,
    amplitude=AMPLITUDE,
    lead_in=LEAD_IN_SAMPLES,
    trailing_silence=TRAILING_SILENCE_SAMPLES,
    invert=False,
):
    """Render a bit sequence as a continuous F2F square wave (int16 LE bytes)."""
    if half_bit < 1:
        raise ValueError("half_bit must be at least 1 sample")
    if amplitude < 1 or amplitude > 32767:
        raise ValueError("amplitude must be between 1 and 32767")

    samples = [0] * lead_in
    level = -amplitude if invert else amplitude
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


def track_to_pcm(
    payload,
    rate=SAMPLE_RATE,
    half_bit=None,
    amplitude=AMPLITUDE,
    track_number=2,
    leading_zeros=LEADING_ZERO_BITS,
    trailing_zeros=TRAILING_ZERO_BITS,
    invert=False,
):
    """Encode a test payload into raw mono 16-bit PCM bytes for ``rate``."""
    if half_bit is None:
        half_bit = max(1, int(round(rate * HALF_BIT_SECONDS)))
    bits = [0] * leading_zeros + track_to_bits(payload, track_number) + [0] * trailing_zeros
    return render_bits(bits, half_bit=half_bit, amplitude=amplitude, invert=invert)


def reverse_pcm(pcm):
    """Reverse the order of 16-bit samples (simulates reading a swipe backwards)."""
    count = len(pcm) // 2
    samples = struct.unpack("<%dh" % count, pcm[: count * 2])
    return struct.pack("<%dh" % count, *samples[::-1])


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
        description="Generate synthetic magnetic-stripe F2F WAV files.",
    )
    parser.add_argument(
        "--outdir",
        default=os.path.join("tests", "fixtures", "wav"),
        help="directory for generated WAV files (default: tests/fixtures/wav)",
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
    parser.add_argument(
        "--track",
        choices=("all", "1", "2", "3"),
        default="all",
        help="track fixture(s) to generate (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    failed = False
    for name, track_number, payload in TRACKS:
        if args.track != "all" and track_number != int(args.track):
            continue
        path = os.path.join(args.outdir, name + ".wav")
        pcm = track_to_pcm(
            payload,
            rate=args.rate,
            half_bit=args.half_bit,
            amplitude=args.amplitude,
            track_number=track_number,
        )
        write_wav(path, pcm, sample_rate=args.rate)
        decoded = decode_swipe(pcm, rate=args.rate, track=track_number)
        if decoded != payload:
            print("MISMATCH %s: expected %s, got %s" % (path, payload, decoded), file=sys.stderr)
            failed = True
        else:
            print("%s  %s" % (path, decoded))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
