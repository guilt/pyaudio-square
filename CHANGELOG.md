# Changelog

## 0.1.0 — 2026-12-24

- Initial PyPI release.
- Packaged the decoder as `pyaudio_square` with the `pyaudio-square` console
  script and `python -m pyaudio_square` support.
- Kept `square_reader.py` as a compatibility wrapper for the original script.
- Deferred the PyAudio import until a swipe is captured, so decoding helpers
  and tests work without PortAudio or card-reader hardware.
- Added `audioop-lts` for Python 3.13+.
- Added optional verbose diagnostics on stderr.
- Added pytest suite with branch-coverage gate, ruff formatting/linting, and a
  CI workflow.
