"""Read PCM WAV files captured from a magnetic-stripe reader."""

from __future__ import absolute_import

import audioop
import wave

from .reader import decode_swipe


def _read_wav(path):
    wav = wave.open(path, "rb")
    try:
        channels = wav.getnchannels()
        width = wav.getsampwidth()
        rate = wav.getframerate()
        if channels not in (1, 2):
            raise ValueError("only mono or stereo PCM WAV files are supported")
        if width not in (1, 2, 3, 4):
            raise ValueError("unsupported WAV sample width: %d bytes" % width)
        if wav.getcomptype() != "NONE":
            raise ValueError("only uncompressed PCM WAV files are supported")
        data = wav.readframes(wav.getnframes())
    finally:
        wav.close()

    if width == 1:
        # WAV 8-bit PCM is unsigned; audioop's 8-bit format is signed.
        data = audioop.bias(data, 1, -128)
        data = audioop.lin2lin(data, 1, 2)
    elif width != 2:
        data = audioop.lin2lin(data, width, 2)

    if channels == 2:
        data = audioop.tomono(data, 2, 0.5, 0.5)

    return data, rate


def read_wav(path):
    """Read a WAV file and return normalized mono 16-bit PCM sample bytes."""
    return _read_wav(path)[0]


def decode_wav(path, track="auto"):
    """Decode a mono/stereo PCM WAV file into the card's track string."""
    data, rate = _read_wav(path)
    return decode_swipe(data, rate=rate, track=track)
