#!/usr/bin/env python
"""Download or remove public reference WAV samples in tests/irl_corpus/.

These files are not redistributed in the repository. Keep real card recordings
private: magnetic-stripe data may contain sensitive payment-card information.
"""

from __future__ import print_function

import argparse
import hashlib
import os
import sys

try:
    from urllib.request import urlopen
except ImportError:  # pragma: no cover - Python 2.7
    from urllib2 import urlopen

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_IRL_DIR = os.path.join(REPO_ROOT, "tests", "irl_corpus")

SAMPLES = [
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
        "Nonannet raw magnetic-head stereo 96 kHz test recording (LGPL-3.0 repo sample; not Square-reader F2F)",
    ),
]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Download or remove public reference WAV samples.")
    parser.add_argument(
        "--outdir",
        default=DEFAULT_IRL_DIR,
        help="corpus directory (default: tests/irl_corpus)",
    )
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    parser.add_argument("--clean", action="store_true", help="remove downloaded corpus files and exit")
    args = parser.parse_args(argv)

    if args.clean:
        removed = []
        for filename, _, _, _ in SAMPLES:
            path = os.path.join(args.outdir, filename)
            if os.path.exists(path):
                os.remove(path)
                removed.append(path)
        sources_path = os.path.join(args.outdir, "SOURCES.txt")
        if os.path.exists(sources_path):
            os.remove(sources_path)
            removed.append(sources_path)
        for path in removed:
            print("removed %s" % path)
        if not removed:
            print("nothing to remove in %s" % args.outdir)
        return 0

    if not os.path.isdir(args.outdir):
        os.makedirs(args.outdir)

    sources = []
    failed = False
    for filename, url, expected_sha256, note in SAMPLES:
        path = os.path.join(args.outdir, filename)
        if os.path.exists(path) and not args.force:
            print("exists  %s" % path)
        else:
            print("fetch   %s" % url)
            try:
                response = urlopen(url, timeout=30)
                try:
                    data = response.read()
                finally:
                    response.close()
            except Exception as error:
                print("FAIL    %s  (%s: %s)" % (url, type(error).__name__, error), file=sys.stderr)
                failed = True
                continue
            digest = hashlib.sha256(data).hexdigest()
            if digest != expected_sha256:
                print("FAIL    %s  checksum mismatch (got %s)" % (url, digest), file=sys.stderr)
                failed = True
                continue
            handle = open(path, "wb")
            try:
                handle.write(data)
            finally:
                handle.close()
            print("saved   %s  (%d bytes)" % (path, len(data)))
        sources.append("%s\n  sha256: %s\n  %s" % (url, expected_sha256, note))

    if sources:
        handle = open(os.path.join(args.outdir, "SOURCES.txt"), "w")
        try:
            handle.write("\n".join(sources) + "\n")
        finally:
            handle.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
