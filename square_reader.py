#!/usr/bin/env python3
"""Backward-compatible entry point.

Prefer the ``pyaudio-square`` console script or ``python -m pyaudio_square``.
"""

from pyaudio_square.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
