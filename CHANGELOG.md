# Changelog

## 0.3.0 — 2026-12-24

- Native CLI retries and timeouts: `--timeout` defaults to 30 s (`0` waits
  forever, timeout exits `124`), `--retries` defaults to 3 extra attempts on
  decode errors (`0` tries once). The shell `until` loop is no longer needed.
- Lower default capture rate to 8000 Hz, with automatic fallback through common
  device rates and a `--rate` override. `SwipeData` carries the actual capture
  rate; `decode_wav` uses the WAV header rate.
- Scale the initial peak-detection threshold window to the sample rate and
  remove fixed capture constants (`CHUNK`, `FORMAT`, `RECORD_SECONDS`, fixed
  read/trim frame counts). Decoding verified down to 8 kHz on the public
  Major Malfunction `mm-track2.wav` reference sample.
- Synthetic example WAVs are now 8 kHz; the generator accepts `--rate` and
  derives half-bit timing from it. Round-trip decoding tested at 8000, 11025,
  16000, 22050, 44100, and 48000 Hz.
- Tests expanded to cover timeout, retry, rate fallback, and sample-rate
  scaling (100% branch coverage).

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
