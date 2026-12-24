"""Shared test data and helpers for the pyaudio-square test suite."""

import os
import struct
import wave

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WAV_DIR = os.path.join(REPO_ROOT, "tests", "fixtures", "wav")

# (fixture filename, track number, expected decoded payload)
TRACKS = [
    ("track1_visa_test.wav", 1, "B4111111111111111^VISA/TEST^29121010000000000000"),
    ("track1_mastercard_test.wav", 1, "B5555555555554444^MC/CARD^3005121345678901"),
    ("track2_visa_test.wav", 2, "4111111111111111=2912101000000000000"),
    ("track2_mastercard_test.wav", 2, "5555555555554444=3005121345678901"),
    ("track3_test.wav", 3, "0112345678901234=291210100000000000000000"),
]

# Fake test PANs for the other card networks (14/15/16-digit PAN lengths).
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


def write_wav(path, rate=8000, channels=1, width=2, frames=b"\x00\x00" * 8):
    wav = wave.open(path, "wb")
    try:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        wav.writeframes(frames)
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
