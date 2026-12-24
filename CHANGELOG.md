# Changelog

## 0.2.0 — 2026-12-24

- Renamed `LICENSE` to `LICENSE.md`.
- Added `--wav PATH` to the CLI and `read_wav` / `decode_wav` helpers for mono
  16-bit PCM WAV files.
- Added `examples/make_magstripe_wav.py` to generate synthetic F2F Track 2 WAV
  files, plus checked-in sample WAVs under `examples/wav/`.
- Added Python 2.7 support alongside Python 3.5+; package metadata moved to
  `setup.cfg`/`setup.py` so Python 2.7 pip can build the sdist, and Python 2.7
  installs PyAudio 0.2.11 via environment markers.
- Validated the decoder against Major Malfunction's public `mm-track2.wav`.
- Added README credits for the original project and contributors.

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
