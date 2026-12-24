import importlib.util
import os
import re
import struct
import wave

import pytest

from pyaudio_square import DecodeError, cli, decode_swipe, decode_wav, read_wav

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WAV_DIR = os.path.join(REPO_ROOT, "examples", "wav")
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


def load_generator():
    path = os.path.join(REPO_ROOT, "examples", "make_magstripe_wav.py")
    spec = importlib.util.spec_from_file_location("make_magstripe_wav", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


@pytest.mark.parametrize("filename,track_number,expected", TRACKS)
def test_checked_in_wav_files_are_mono_16bit_pcm(filename, track_number, expected):
    wav = wave.open(os.path.join(WAV_DIR, filename), "rb")
    try:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 8000
        assert wav.getnframes() > 0
    finally:
        wav.close()


@pytest.mark.parametrize("filename,track_number,expected", TRACKS)
def test_decode_wav_pipeline(filename, track_number, expected):
    path = os.path.join(WAV_DIR, filename)
    pcm = read_wav(path)
    assert isinstance(pcm, bytes)
    assert decode_swipe(pcm, rate=8000) == expected
    assert decode_swipe(pcm, rate=8000, track=track_number) == expected
    assert decode_wav(path) == expected
    assert decode_wav(path, track=track_number) == expected
    if track_number == 1:
        with pytest.raises(DecodeError):
            decode_wav(path, track=2)
    else:
        with pytest.raises(DecodeError):
            decode_wav(path, track=1)


@pytest.mark.parametrize("filename,track_number,expected", TRACKS)
def test_cli_decodes_wav_file(filename, track_number, expected, capsys):
    path = os.path.join(WAV_DIR, filename)
    assert cli.main(["--wav", path]) == 0
    captured = capsys.readouterr()
    assert captured.out == expected + "\n"
    assert captured.err == ""

    assert cli.main(["--wav", path, "--track", str(track_number)]) == 0
    captured = capsys.readouterr()
    assert captured.out == expected + "\n"
    assert captured.err == ""


def test_cli_wav_wrong_track_reports_decode_error(capsys):
    path = os.path.join(WAV_DIR, "track1_visa_test.wav")
    assert cli.main(["--wav", path, "--track", "2"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err


def test_decode_wav_passes_header_rate_and_track_to_decoder(monkeypatch, tmp_path):
    import pyaudio_square.wav as wav_module

    path = str(tmp_path / "custom-rate.wav")
    write_wav(path, rate=16000)
    seen = {}

    def fake_decode(data, rate=None, track="auto"):
        seen["rate"] = rate
        seen["track"] = track
        seen["data"] = data
        return "ok"

    monkeypatch.setattr(wav_module, "decode_swipe", fake_decode)

    assert decode_wav(path, track=2) == "ok"
    assert seen["rate"] == 16000
    assert seen["track"] == 2
    assert seen["data"] == b"\x00\x00" * 8


@pytest.mark.parametrize("rate", [8000, 11025, 16000, 22050, 44100, 48000])
def test_generator_round_trips_across_sample_rates(rate):
    gen = load_generator()
    for _, track_number, expected in TRACKS:
        pcm = gen.track_to_pcm(expected, rate=rate, track_number=track_number)
        assert decode_swipe(pcm, rate=rate) == expected
        assert decode_swipe(pcm, rate=rate, track=track_number) == expected


@pytest.mark.parametrize("_,track_number,payload", TRACKS)
def test_generator_robust_to_reverse_and_inverted_polarity(_, track_number, payload):
    gen = load_generator()
    pcm = gen.track_to_pcm(payload, track_number=track_number)
    assert decode_swipe(gen.reverse_pcm(pcm), rate=8000) == payload
    inverted = gen.track_to_pcm(payload, track_number=track_number, invert=True)
    assert decode_swipe(inverted, rate=8000) == payload
    reversed_inverted = gen.reverse_pcm(inverted)
    assert decode_swipe(reversed_inverted, rate=8000) == payload


@pytest.mark.parametrize("_,track_number,payload", TRACKS)
def test_generator_robust_to_preamble_amplitude_and_few_zeros(_, track_number, payload):
    gen = load_generator()
    for leading_zeros in (3, 4, 6, 8, 12, 32, 80):
        pcm = gen.track_to_pcm(payload, track_number=track_number, leading_zeros=leading_zeros)
        assert decode_swipe(pcm, rate=8000) == payload
    for amplitude in (200, 32767):
        pcm = gen.track_to_pcm(payload, track_number=track_number, amplitude=amplitude)
        assert decode_swipe(pcm, rate=8000) == payload


def test_generator_cli_custom_rate_and_track_filter(tmp_path):
    gen = load_generator()
    outdir = str(tmp_path / "wavs")
    assert gen.main(["--rate", "16000", "--outdir", outdir]) == 0
    for filename, _, expected in TRACKS:
        assert os.path.exists(os.path.join(outdir, filename))
        assert decode_wav(os.path.join(outdir, filename)) == expected

    track1_dir = str(tmp_path / "track1")
    assert gen.main(["--track", "1", "--outdir", track1_dir]) == 0
    assert sorted(os.listdir(track1_dir)) == [
        "track1_amex_test.wav",
        "track1_diners_test.wav",
        "track1_discover_test.wav",
        "track1_jcb_test.wav",
        "track1_mastercard_test.wav",
        "track1_rupay_test.wav",
        "track1_unionpay_test.wav",
        "track1_visa_test.wav",
    ]


@pytest.mark.parametrize("width", [1, 2, 3, 4])
@pytest.mark.parametrize("channels", [1, 2])
def test_decode_wav_supports_pcm_widths_and_stereo(tmp_path, width, channels):
    gen = load_generator()
    payload = TRACKS[2][2]
    pcm = gen.track_to_pcm(payload, track_number=2)
    path = str(tmp_path / ("w%d-c%d.wav" % (width, channels)))
    frames = build_frames(pcm, width, channels)
    write_wav(path, rate=8000, channels=channels, width=width, frames=frames)

    assert decode_wav(path) == payload
    assert cli.main(["--wav", path]) == 0


def test_decode_wav_rejects_more_than_two_channels(tmp_path, capsys):
    path = str(tmp_path / "three-channel.wav")
    write_wav(path, channels=3, frames=b"\x00\x00" * 12)

    with pytest.raises(ValueError, match="mono or stereo"):
        decode_wav(path)

    assert cli.main(["--wav", path]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "mono or stereo" in captured.err


def test_cli_reports_invalid_wav(tmp_path, capsys):
    path = tmp_path / "not-a.wav"
    path.write_bytes(b"not a riff wave file")

    with pytest.raises(wave.Error):
        decode_wav(str(path))

    assert cli.main(["--wav", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err


def test_cli_reports_missing_wav(tmp_path, capsys):
    path = str(tmp_path / "missing.wav")

    assert cli.main(["--wav", path]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err


@pytest.mark.parametrize("_,track_number,payload", TRACKS)
def test_decoder_tolerates_low_amplitude_noise(_, track_number, payload):
    gen = load_generator()
    pcm = gen.track_to_pcm(payload, track_number=track_number)
    samples = pcm_samples(pcm)
    noisy = struct.pack(
        "<%dh" % len(samples),
        *[max(-32768, min(32767, value + (97 if i % 2 else -83))) for i, value in enumerate(samples)],
    )
    assert decode_swipe(noisy, rate=8000) == payload


def test_read_wav_rejects_unsupported_sample_width(monkeypatch):
    import pyaudio_square.wav as wav_module

    class FakeWav:
        def getnchannels(self):
            return 1

        def getsampwidth(self):
            return 5

        def getframerate(self):
            return 8000

        def getcomptype(self):
            return "NONE"

        def close(self):
            pass

    monkeypatch.setattr(wav_module.wave, "open", lambda *args, **kwargs: FakeWav())
    with pytest.raises(ValueError, match="unsupported WAV sample width: 5 bytes"):
        read_wav("fake.wav")


def test_read_wav_rejects_compressed_wav(monkeypatch):
    import pyaudio_square.wav as wav_module

    class FakeWav:
        def getnchannels(self):
            return 1

        def getsampwidth(self):
            return 2

        def getframerate(self):
            return 8000

        def getcomptype(self):
            return "G.711"

        def close(self):
            pass

    monkeypatch.setattr(wav_module.wave, "open", lambda *args, **kwargs: FakeWav())
    with pytest.raises(ValueError, match="uncompressed PCM WAV"):
        read_wav("fake.wav")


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


@pytest.mark.parametrize("key,pan", ALL_CARD_PANS)
def test_fake_pan_meets_luhn_and_network_rules(key, pan):
    _, pattern, lengths = NETWORK_RULES[key]
    assert pan.isdigit()
    assert len(pan) in lengths
    assert re.match(pattern, pan) is not None
    assert luhn_valid(pan)


@pytest.mark.parametrize("filename,track_number,payload", TRACKS)
def test_fixture_track_format_length_and_service_code(filename, track_number, payload):
    assert len(payload) + 3 <= (79 if track_number == 1 else (40 if track_number == 2 else 107))
    if track_number == 3:
        return
    if track_number == 1:
        parts = payload.split("^")
        assert len(parts) == 3
        assert parts[0].startswith("B")
        pan = parts[0][1:]
        tail = parts[2]
    else:
        pan, tail = payload.split("=", 1)
    expiry, service = tail[:4], tail[4:7]
    assert 1 <= int(expiry[2:4]) <= 12
    assert service in ("101", "121")
    key = filename.split("_")[1]
    _, pattern, lengths = NETWORK_RULES[key]
    assert len(pan) in lengths
    assert re.match(pattern, pan) is not None
    assert luhn_valid(pan)
