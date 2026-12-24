"""Shared test data, WAV builders, fixture generator, and IRL corpus helpers."""

from __future__ import print_function

import argparse
import hashlib
import os
import struct
import sys
import wave

try:
    from urllib.request import urlopen
except ImportError:  # pragma: no cover - Python 2.7
    from urllib2 import urlopen

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from pyaudio_square import decode_swipe  # noqa: E402

WAV_DIR = os.path.join(REPO_ROOT, "tests", "fixtures", "wav")
DEFAULT_IRL_DIR = os.path.join(REPO_ROOT, "tests", "irl_corpus")

# Synthetic F2F rendering defaults.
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

# (fixture filename, track number, payload/expected decoded text)
# Fake test tracks only; no real card data.
TRACKS = [
    ("track1_visa_test.wav", 1, "B4111111111111111^VISA/TEST^29121010000000000000"),
    ("track1_mastercard_test.wav", 1, "B5555555555554444^MC/CARD^3005121345678901"),
    ("track2_visa_test.wav", 2, "4111111111111111=2912101000000000000"),
    ("track2_mastercard_test.wav", 2, "5555555555554444=3005121345678901"),
    ("track3_test.wav", 3, "0112345678901234=291210100000000000000000"),
]

# Extra synthetic, Luhn-valid PANs covering common card networks and PAN
# lengths (14-digit Diners, 15-digit AmEx, 16-digit others). Made-up numbers
# for decoder tests only.
EXTRA_CARDS = [
    ("amex", "341234567890127", "AMEX"),
    ("discover", "6011123456789019", "DISCOVER"),
    ("rupay", "6070931234567897", "RUPAY"),
    ("unionpay", "6200001234567892", "UNIONPAY"),
    ("jcb", "3528123456789012", "JCB"),
    ("diners", "36123456789013", "DINERS"),
]
for _key, _pan, _label in EXTRA_CARDS:
    TRACKS.append(
        (
            "track1_%s_test.wav" % _key,
            1,
            "B%s^%s/TEST^29121010000000000000" % (_pan, _label),
        )
    )
    TRACKS.append(("track2_%s_test.wav" % _key, 2, "%s=2912101000000000000" % _pan))

# key -> (network name, IIN/prefix regex, allowed PAN lengths)
NETWORK_RULES = {
    "visa": ("Visa", r"^4", (13, 16, 19)),
    "mastercard": (
        "Mastercard",
        r"^(5[1-5]|2(22[1-9]|2[3-9][0-9]|[3-6][0-9]{2}|7[01][0-9]|720))",
        (16,),
    ),
    "amex": ("AmEx", r"^3[47]", (15,)),
    "discover": (
        "Discover",
        r"^(6011|65|64[4-9]|622(12[6-9]|1[3-9][0-9]|[2-8][0-9]{2}|9[01][0-9]|92[0-5]))",
        (16, 17, 18, 19),
    ),
    "rupay": ("RuPay", r"^(60|65|81|82|508)", (16,)),
    "unionpay": ("UnionPay", r"^62", (16, 17, 18, 19)),
    "jcb": ("JCB", r"^35(2[89]|[3-8][0-9])", (16, 17, 18, 19)),
    "diners": ("Diners Club", r"^3(0[0-5]|[689])", (14, 16, 17, 18, 19)),
}
ALL_CARD_PANS = [("visa", "4111111111111111"), ("mastercard", "5555555555554444")] + [
    (key, pan) for key, pan, _ in EXTRA_CARDS
]

# Public reference samples for the IRL corpus (downloaded on demand, never
# committed): (filename, URL, SHA-256, note).
IRL_SAMPLES = [
    (
        "mm-track1.wav",
        "http://www.alcrypto.co.uk/magstripe/mm-track1.wav",
        "a391e22b216239e6c4c4c817cc4c8894c199a9a7abd0c81542dbfc896388c9f2",
        "Major Malfunction Track 1 F2F reference sample (public alcrypto.co.uk)",
    ),
    (
        "mm-track2.wav",
        "http://www.alcrypto.co.uk/magstripe/mm-track2.wav",
        "31a59b9589a935396b06a7b5e8b64a4f5f338280fca07a85bb9764ef9f1e94a3",
        "Major Malfunction Track 2 F2F reference sample (public alcrypto.co.uk)",
    ),
    (
        "nonannet_test-recording.wav",
        "https://raw.githubusercontent.com/Nonannet/Magnetic-Card-Data-Decoder/HEAD/bin/test-recording.wav",
        "6123fc3f517c5e9f99016781ecd383d0fcf25f934e0f87818873cf0d5caab5e0",
        "Nonannet raw magnetic-head stereo 96 kHz test recording (not Square-reader F2F)",
    ),
]


def luhn_valid(pan):
    total = 0
    for index, char in enumerate(reversed(pan)):
        digit = int(char)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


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


def write_wav_file(path, pcm, sample_rate=SAMPLE_RATE):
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


def pcm_samples(pcm):
    return list(struct.unpack("<%dh" % (len(pcm) // 2), pcm))


def encode_sample(value, width):
    if width == 1:
        return bytes(bytearray([max(0, min(255, (value >> 8) + 128))]))
    if width == 2:
        return struct.pack("<h", value)
    if width == 3:
        return struct.pack("<i", value << 8)[:3]
    if width == 4:
        return struct.pack("<i", value << 16)
    raise ValueError(width)


def build_frames(pcm, width, channels):
    samples = pcm_samples(pcm)
    if channels == 1:
        return b"".join(encode_sample(value, width) for value in samples)
    return b"".join(encode_sample(value, width) * channels for value in samples)


def write_wav(path, rate=8000, channels=1, width=2, frames=b"\x00\x00" * 8):
    """Write an arbitrary test WAV file (used for format/error tests)."""
    wav = wave.open(path, "wb")
    try:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        wav.writeframes(frames)
    finally:
        wav.close()


def irl_dirs():
    """Directories searched by tests/test_irl_samples.py."""
    env_dirs = os.environ.get("PYAUDIO_SQUARE_IRL_DIR", "")
    dirs = [path for path in env_dirs.split(os.pathsep) if path]
    return dirs or [DEFAULT_IRL_DIR]


def discover_irl_wavs(dirs=None):
    files = []
    for folder in dirs if dirs is not None else irl_dirs():
        if not os.path.isdir(folder):
            continue
        for root, subdirs, names in os.walk(folder):
            subdirs.sort()
            for name in sorted(names):
                if name.lower().endswith(".wav"):
                    files.append(os.path.join(root, name))
    return files


def fetch_irl_corpus(outdir=DEFAULT_IRL_DIR, force=False, quiet=False):
    """Download public reference samples; return True when all succeed."""
    if not os.path.isdir(outdir):
        os.makedirs(outdir)

    def report(message):
        if not quiet:
            print(message)

    sources = []
    failed = False
    for filename, url, expected_sha256, note in IRL_SAMPLES:
        path = os.path.join(outdir, filename)
        if os.path.exists(path) and not force:
            report("exists  %s" % path)
        else:
            report("fetch   %s" % url)
            try:
                response = urlopen(url, timeout=30)
                try:
                    data = response.read()
                finally:
                    response.close()
            except Exception as error:
                report("FAIL    %s  (%s: %s)" % (url, type(error).__name__, error))
                failed = True
                continue
            digest = hashlib.sha256(data).hexdigest()
            if digest != expected_sha256:
                report("FAIL    %s  checksum mismatch (got %s)" % (url, digest))
                failed = True
                continue
            handle = open(path, "wb")
            try:
                handle.write(data)
            finally:
                handle.close()
            report("saved   %s  (%d bytes)" % (path, len(data)))
        sources.append("%s\n  sha256: %s\n  %s" % (url, expected_sha256, note))

    if sources:
        handle = open(os.path.join(outdir, "SOURCES.txt"), "w")
        try:
            handle.write("\n".join(sources) + "\n")
        finally:
            handle.close()
    return not failed


def clean_irl_corpus(outdir=DEFAULT_IRL_DIR, quiet=False):
    """Remove downloaded public corpus files; leave custom local WAVs alone."""
    removed = 0
    for filename, _, _, _ in IRL_SAMPLES:
        path = os.path.join(outdir, filename)
        if os.path.exists(path):
            os.remove(path)
            removed += 1
            if not quiet:
                print("removed %s" % path)
    sources_path = os.path.join(outdir, "SOURCES.txt")
    if os.path.exists(sources_path):
        os.remove(sources_path)
        removed += 1
        if not quiet:
            print("removed %s" % sources_path)
    if not removed and not quiet:
        print("nothing to remove in %s" % outdir)
    return removed


def main(argv=None):
    """Regenerate synthetic WAV fixtures in tests/fixtures/wav/."""
    parser = argparse.ArgumentParser(
        description="Generate synthetic magnetic-stripe F2F WAV fixtures.",
    )
    parser.add_argument(
        "--outdir",
        default=WAV_DIR,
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
    for filename, track_number, payload in TRACKS:
        if args.track != "all" and track_number != int(args.track):
            continue
        path = os.path.join(args.outdir, filename)
        pcm = track_to_pcm(
            payload,
            rate=args.rate,
            half_bit=args.half_bit,
            amplitude=args.amplitude,
            track_number=track_number,
        )
        write_wav_file(path, pcm, sample_rate=args.rate)
        decoded = decode_swipe(pcm, rate=args.rate, track=track_number)
        if decoded != payload:
            print("MISMATCH %s: expected %s, got %s" % (path, payload, decoded), file=sys.stderr)
            failed = True
        else:
            print("%s  %s" % (path, decoded))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
