import os
import struct

import pytest

from pyaudio_square import decode_swipe, decode_wav
from tests.support import TRACKS, pcm_samples


@pytest.mark.parametrize("rate", [8000, 11025, 16000, 22050, 44100, 48000])
def test_generator_round_trips_across_sample_rates(wav_gen, rate):
    for _, track_number, expected in TRACKS:
        pcm = wav_gen.track_to_pcm(expected, rate=rate, track_number=track_number)
        assert decode_swipe(pcm, rate=rate) == expected
        assert decode_swipe(pcm, rate=rate, track=track_number) == expected


@pytest.mark.parametrize("_,track_number,payload", TRACKS)
def test_generator_robust_to_reverse_and_inverted_polarity(wav_gen, _, track_number, payload):
    pcm = wav_gen.track_to_pcm(payload, track_number=track_number)
    assert decode_swipe(wav_gen.reverse_pcm(pcm), rate=8000) == payload
    inverted = wav_gen.track_to_pcm(payload, track_number=track_number, invert=True)
    assert decode_swipe(inverted, rate=8000) == payload
    reversed_inverted = wav_gen.reverse_pcm(inverted)
    assert decode_swipe(reversed_inverted, rate=8000) == payload


@pytest.mark.parametrize("_,track_number,payload", TRACKS)
def test_generator_robust_to_preamble_amplitude_and_few_zeros(wav_gen, _, track_number, payload):
    for leading_zeros in (3, 4, 6, 8, 12, 32, 80):
        pcm = wav_gen.track_to_pcm(payload, track_number=track_number, leading_zeros=leading_zeros)
        assert decode_swipe(pcm, rate=8000) == payload
    for amplitude in (200, 32767):
        pcm = wav_gen.track_to_pcm(payload, track_number=track_number, amplitude=amplitude)
        assert decode_swipe(pcm, rate=8000) == payload


@pytest.mark.parametrize("_,track_number,payload", TRACKS)
def test_decoder_tolerates_low_amplitude_noise(wav_gen, _, track_number, payload):
    pcm = wav_gen.track_to_pcm(payload, track_number=track_number)
    samples = pcm_samples(pcm)
    noisy = struct.pack(
        "<%dh" % len(samples),
        *[max(-32768, min(32767, value + (97 if i % 2 else -83))) for i, value in enumerate(samples)],
    )
    assert decode_swipe(noisy, rate=8000) == payload


def test_generator_cli_custom_rate_and_track_filter(wav_gen, tmp_path):
    outdir = str(tmp_path / "wavs")
    assert wav_gen.main(["--rate", "16000", "--outdir", outdir]) == 0
    for filename, _, expected in TRACKS:
        assert os.path.exists(os.path.join(outdir, filename))
        assert decode_wav(os.path.join(outdir, filename)) == expected

    track1_dir = str(tmp_path / "track1")
    assert wav_gen.main(["--track", "1", "--outdir", track1_dir]) == 0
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


def test_generator_validates_encoding_inputs(wav_gen):
    with pytest.raises(ValueError, match="not BCD encodable"):
        wav_gen.encode_char("A")
    with pytest.raises(ValueError, match="not Track 1 encodable"):
        wav_gen.encode_track1_char("a")
    with pytest.raises(ValueError, match="unsupported track number"):
        wav_gen.track_to_bits("123", track_number=4)
    with pytest.raises(ValueError, match="half_bit"):
        wav_gen.render_bits([0], half_bit=0)
    with pytest.raises(ValueError, match="amplitude"):
        wav_gen.render_bits([0], amplitude=0)
    with pytest.raises(ValueError, match="amplitude"):
        wav_gen.render_bits([0], amplitude=32768)
