import argparse
import sys

from . import __version__
from .reader import DecodeError, decode_swipe, get_swipe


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
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print audio-level diagnostics to stderr while listening",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    try:
        data = get_swipe(verbose=args.verbose)
        print(decode_swipe(data))
    except DecodeError as decode_error:
        print(decode_error, file=sys.stderr)
        return 1

    return 0
