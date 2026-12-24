from __future__ import print_function

import argparse
import sys
import time
import wave

from . import __version__
from .reader import DecodeError, SwipeTimeout, decode_swipe, get_swipe
from .wav import decode_wav

DEFAULT_TIMEOUT = 30.0
DEFAULT_RETRIES = 3
TIMEOUT_EXIT_CODE = 124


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
        help="decode a PCM WAV file instead of listening on the microphone",
    )
    source.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print audio-level diagnostics to stderr while listening",
    )
    parser.add_argument(
        "--track",
        choices=("auto", "1", "2", "3"),
        default="auto",
        help="magstripe track to decode (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        metavar="SECONDS",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="overall time limit in seconds; 0 waits forever (default: %(default)s)",
    )
    parser.add_argument(
        "--retries",
        metavar="N",
        type=int,
        default=DEFAULT_RETRIES,
        help="retry a failed decode up to N times; 0 tries once (default: %(default)s)",
    )
    parser.add_argument(
        "--rate",
        metavar="HZ",
        type=int,
        default=None,
        help="input sample rate in Hz (default: auto, starting at 8000 Hz)",
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.timeout < 0:
        parser.error("--timeout must be >= 0")
    if args.retries < 0:
        parser.error("--retries must be >= 0")
    if args.rate is not None and args.rate <= 0:
        parser.error("--rate must be > 0")

    track = None if args.track == "auto" else int(args.track)

    if args.wav:
        try:
            print(decode_wav(args.wav, track=track))
        except (DecodeError, EOFError, IOError, OSError, ValueError, wave.Error) as error:
            print(error, file=sys.stderr)
            return 1
        return 0

    clock = getattr(time, "monotonic", time.time)
    deadline = None if args.timeout == 0 else clock() + args.timeout
    attempts = args.retries + 1

    for attempt in range(1, attempts + 1):
        remaining = None if deadline is None else deadline - clock()
        if remaining is not None and remaining <= 0:
            print("timed out waiting for a swipe", file=sys.stderr)
            return TIMEOUT_EXIT_CODE

        try:
            captured = get_swipe(verbose=args.verbose, rate=args.rate, timeout=remaining)
            track_text = decode_swipe(captured, track=track)
        except SwipeTimeout as error:
            print(error, file=sys.stderr)
            return TIMEOUT_EXIT_CODE
        except DecodeError as error:
            if attempt >= attempts:
                print(error, file=sys.stderr)
                return 1
            print("decode failed (%s); retry %d/%d" % (error, attempt, args.retries), file=sys.stderr)
            continue
        except (IOError, OSError, ValueError) as error:
            print(error, file=sys.stderr)
            return 1

        print(track_text)
        return 0

    return 1  # pragma: no cover - loop either returns or raises
