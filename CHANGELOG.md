# Changelog

## 0.7.3 — 2026-12-24

- Remove `tests/tools/` and its scripts entirely. Fold the synthetic WAV
  generator and public-corpus fetch/clean helpers into `tests/support.py`
  (run `python -m tests.support` or `make fixtures` for fixtures), and drop
  the separate `check_wavs.py`/`fetch_irl_samples.py` CLIs.
- `tests/conftest.py` now handles the IRL corpus prerequisite: pytest fetches
  the public samples into `tests/irl_corpus/` before collection and registers
  an `atexit` cleanup that removes only downloaded files (custom local WAVs
  remain). `make irl` runs the IRL corpus tests; `make tests` runs the suite;
  no shell fetch/cleanup trap is needed.
- Move all WAV fixtures to `tests/fixtures/wav/` only; `tests/test_corpus.py`
  replaces `test_tools.py` and covers corpus helpers.
- Simplify docs (`README.md`, standard `DEVELOP.md`, `tests/irl_corpus/README.md`)
  around the single `tests/` tree; CI drops separate corpus fetch/cleanup steps.
- Version 0.7.3.

## 0.7.2 — 2026-12-24

- Consolidate all test assets under `tests/`: move generated WAV fixtures from
  `examples/wav/` to `tests/fixtures/wav/`, keep helper scripts in
  `tests/tools/`, and remove the top-level `examples/` directory.
- Replace `HOW_TO_VERIFY.md` with the standard contributor guide
  `DEVELOP.md` (workflow, layout, tests, IRL corpus, compatibility, release
  checklist); rename the `make examples` target to `make fixtures`.
- Update CI/legacy paths and package metadata for the new fixture locations;
  fixtures remain included in sdists, IRL corpus stays excluded.
- Version 0.7.2.

## 0.7.1 — 2026-12-24

- Clean up `tests/`: move helper scripts into `tests/tools/`, add `conftest.py`
  with a session `wav_gen` fixture, and extract shared fixture data/builders
  into `tests/support.py`.
- Split the monolithic WAV tests into `test_wav.py`, `test_generator.py`, and
  `test_pan_rules.py`; add `test_tools.py` covering `check_wavs` and
  `fetch_irl_samples --clean`/checksum/error paths.
- Update Makefile, CI, README and HOW_TO_VERIFY to the new `tests/tools/` paths.
- `make tests`: 222 collected, 221 passed, 1 known raw-head xfail, 100% branch
  coverage.

## 0.7.0 — 2026-12-24

- Move test tooling from `examples/` to `tests/`: `make_magstripe_wav.py`,
  `fetch_irl_samples.py`, `check_wavs.py`, and the gitignored
  `tests/irl_corpus/` drop folder. `examples/` now holds only generated WAV
  fixtures.
- `make tests` and CI now fetch the public IRL corpus before pytest and remove
  it afterward with `fetch_irl_samples.py --clean`; pytest accepts
  `PYAUDIO_SQUARE_IRL_DIR` and marks the known raw-head sample as xfail.
- Remove the legacy root `square_reader.py` script. Install `square-reader` and
  `square_reader` console scripts as aliases of `pyaudio-square`.
- Update README/HOW_TO_VERIFY for the new layout and flow; version 0.7.0.

## 0.6.0 — 2026-12-24

- Update README header badges to simple, encoded, version-free static badges
  (fixes the broken/truncated GitHub badge URLs).
- Add local IRL sample corpus tooling:
  - `examples/check_wavs.py` / `make irl` decodes every WAV in a directory (or
    listed files) and reports pass/fail with nonzero exit on failures.
  - `examples/fetch_irl_samples.py` / `make irl-fetch` downloads public
    reference samples (alcrypto `mm-track1.wav`, `mm-track2.wav`, Nonannet
    raw-head test recording) with SHA-256 checks.
  - `examples/irl/` holds local samples (WAVs and `SOURCES.txt` are gitignored
    so real card data is not committed); `tests/test_irl_samples.py` runs over
    `PYAUDIO_SQUARE_IRL_DIR` when set.
- Public corpus check: alcrypto Track 1 and Track 2 samples decode; the
  Nonannet stereo 96 kHz raw magnetic-head capture fails with
  `No Peaks Detected` (raw head capture, not Square-reader F2F).
- Add regression tests for Luhn/network-prefix/length checks on all fixture
  PANs; 210 tests at 100% branch coverage.

## 0.5.1 — 2026-12-24

- Add synthetic Luhn-valid Track 1 and Track 2 WAV fixtures for AmEx
  (15-digit PAN), Discover, RuPay, UnionPay, JCB, and Diners Club (14-digit
  PAN), alongside Visa and Mastercard. All use made-up test PANs.
- Generator now produces 17 fixtures (Tracks 1/2 for eight card networks plus
  the generic Track 3 fixture); tests expanded to 185 cases at 100% branch
  coverage.

## 0.5.0 — 2026-12-24

- Add Track 1 support: 7-bit alphanumeric encoding/decoding (6 data bits + odd
  parity), `%` / `?` sentinels, LRC validation, `alnum_chr`,
  `get_track1_chars`, and Track 1 WAV fixtures.
- Explicitly support Track 3 (same 5-bit BCD framing as Track 2) with a Track 3
  fixture and tests.
- Add ``--track auto|1|2|3`` to the CLI and `track=` to `decode_swipe` /
  `decode_wav`; auto tries Track 2/3 BCD first, then Track 1.
- Robustness: alternate sync alignments for short preambles (works with as few
  as three leading zero bits), reversed sample order (backwards swipes),
  inverted polarity, low-amplitude noise, and amplitudes down to 200 LSB.
- Add clear errors: `No Peaks Detected`, `Bad Parity` (strict nonzero even
  parity groups), plus unsupported-track validation.
- WAV input now normalizes stereo PCM and 8/16/24/32-bit PCM to mono 16-bit;
  rejects unsupported channel counts, sample widths, and compressed WAVs with
  clear messages.
- Example generator emits five 8 kHz fixtures covering Tracks 1, 2, and 3, with
  62-bit ISO-style clocking zeros, and accepts `--track` plus reverse/polarity
  helpers.
- Tests expanded to 113 cases with 100% branch coverage.

## 0.4.0 — 2026-12-24

- Stream `get_bits`, `get_bytes`, and `decode_swipe` so large recordings do not
  materialize full peak/bit lists and decoding stops after the LRC is checked.
- Use a compact `memoryview` (Python 3) / `array` (Python 2.7) sample view in
  `get_peaks` instead of building a Python int list for every sample; trim
  captured audio with index offsets instead of repeated whole-buffer copies.
- Explicitly stop/close the input stream and terminate PortAudio on success,
  timeout, and errors; fail fast on non-rate device errors instead of trying
  every fallback rate.
- Copy the LRC start byte to avoid mutating caller-supplied byte lists; catch
  `EOFError` for malformed WAV input.
- Keep `requirements.txt` Python/PyAudio markers consistent with `setup.cfg`
  and include `examples` + `setup.py` in the CI lint command.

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
