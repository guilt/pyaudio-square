"""Read mono 16-bit PCM WAV files captured from a Square Card Reader."""

from __future__ import absolute_import

import wave

from .reader import decode_swipe


def read_wav(path):
    """Read a mono 16-bit PCM WAV file and return its raw sample bytes."""
    wav = wave.open(path, "rb")
    try:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError("only mono 16-bit PCM WAV files are supported")
        return wav.readframes(wav.getnframes())
    finally:
        wav.close()


def decode_wav(path):
    """Decode a mono 16-bit PCM WAV file into the card's track string."""
    return decode_swipe(read_wav(path))
