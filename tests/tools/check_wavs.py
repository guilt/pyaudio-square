#!/usr/bin/env python
"""Decode a directory or list of WAV files and report pass/fail results.

Works on Python 2.7+ and Python 3. Real card recordings can contain sensitive
card data; keep them local and do not commit them to the repository.
"""

from __future__ import print_function

import argparse
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from pyaudio_square import decode_wav  # noqa: E402


def find_wavs(paths):
    files = []
    for path in paths:
        if os.path.isdir(path):
            for root, dirs, names in os.walk(path):
                dirs.sort()
                for name in sorted(names):
                    if name.lower().endswith(".wav"):
                        files.append(os.path.join(root, name))
        else:
            files.append(path)
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description="Decode WAV samples and report pass/fail.")
    parser.add_argument(
        "paths",
        nargs="*",
        default=[os.path.join(REPO_ROOT, "tests", "irl_corpus")],
        help="WAV files or directories to scan (default: tests/irl_corpus)",
    )
    parser.add_argument(
        "--track",
        choices=("auto", "1", "2", "3"),
        default="auto",
        help="magstripe track to decode (default: %(default)s)",
    )
    args = parser.parse_args(argv)
    track = None if args.track == "auto" else int(args.track)
    wavs = find_wavs(args.paths)

    if not wavs:
        print("No WAV files found in: %s" % " ".join(args.paths), file=sys.stderr)
        return 2

    passed = 0
    for path in wavs:
        try:
            decoded = decode_wav(path, track=track)
        except Exception as error:
            print("FAIL  %s  (%s: %s)" % (path, type(error).__name__, error))
        else:
            passed += 1
            print("OK    %s  %s" % (path, decoded))

    print("\n%d/%d WAV files decoded" % (passed, len(wavs)))
    return 0 if passed == len(wavs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
