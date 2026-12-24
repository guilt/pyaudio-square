from __future__ import print_function

import argparse
import sys
import wave

from . import __version__
from .reader import DecodeError, decode_swipe, get_swipe
from .wav import decode_wav


def build_parser():
    parser = argparse.ArgumentParser(
        prog="pyaudio-square",
        description="Read a magnetic-stripe card swipe from a Square Card Reader.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s " + __version__,
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--wav",
        metavar="PATH",
        help="decode a mono 16-bit PCM WAV file instead of listening on the microphone",
    )
    source.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print audio-level diagnostics to stderr while listening",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    try:
        if args.wav:
            track = decode_wav(args.wav)
        else:
            track = decode_swipe(get_swipe(verbose=args.verbose))
        print(track)
    except (DecodeError, IOError, OSError, ValueError, wave.Error) as error:
        print(error, file=sys.stderr)
        return 1

    return 0
