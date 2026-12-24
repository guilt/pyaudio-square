# Developing pyaudio-square

Contributor and maintainer guide: local workflow, repository layout, tests,
IRL corpus checks, compatibility, and release process. For user-facing usage see
the [README](README.md).

## Quick commands

```bash
python -m pip install -e ".[dev]"
make tests        # fetch public IRL corpus, run pytest + coverage, remove corpus
make lint         # ruff format + check
make fixtures     # regenerate tests/fixtures/wav/*.wav
make irl-fetch    # download public reference samples into tests/irl_corpus/
make irl          # decode every WAV in tests/irl_corpus/ and report OK/FAIL
make build        # build sdist + wheel into dist/
```

`make tests` requires network access for the public IRL corpus prerequisite.
Without the corpus, run `PYTHONPATH=. python -m pytest tests` (IRL tests skip).

## Requirements

- Runtime: Python 2.7 or Python 3.5+ (single codebase), PyAudio + PortAudio for
  live microphone capture. Python 2.7 installs PyAudio 0.2.11 via environment
  markers; Python 3.13+ installs `audioop-lts` because `audioop` was removed.
- Development tools target Python 3.9+ (`dev` extra / Pipfile): pytest,
  pytest-cov, coverage, ruff, build, twine.
- A card reader is not needed for tests: PyAudio is replaced with a fake input
  stream and WAV decoding is exercised directly.

## Project layout

| Path | Responsibility |
|---|---|
| `pyaudio_square/reader.py` | capture (`get_swipe`), peak/bit/byte/character decoding, Track 1/2/3 selection, `SwipeData`/`SwipeTimeout`/`DecodeError` |
| `pyaudio_square/wav.py` | PCM WAV normalization (mono/stereo, 8/16/24/32-bit → mono 16-bit) and `decode_wav` |
| `pyaudio_square/cli.py`, `__main__.py` | CLI flags/retries/timeout/rate/track; `pyaudio-square`, `square-reader`, `square_reader` entry points |
| `tests/test_*.py` | pytest suite (`reader`, `cli`, `wav`, `generator`, `pan_rules`, `tools`, `irl_samples`) |
| `tests/support.py`, `tests/conftest.py` | shared fixture data/builders and session `wav_gen` fixture |
| `tests/tools/` | `make_magstripe_wav.py` (fixture generator), `fetch_irl_samples.py` (corpus download/clean), `check_wavs.py` (per-file reporter) |
| `tests/fixtures/wav/` | 17 checked-in synthetic 8 kHz F2F WAVs: Track 1/2 for Visa, Mastercard, AmEx, Discover, RuPay, UnionPay, JCB, Diners Club + Track 3 |
| `tests/irl_corpus/` | gitignored local/public IRL corpus drop folder (`README.md` tracked) |
| `setup.cfg`, `setup.py`, `pyproject.toml` | package metadata/tool config with Python 2.7–compatible sdist build |
| `Makefile`, `.github/workflows/ci.yml` | local tasks and CI matrix (Python 2.7 sdist + Docker, 3.9–3.13) |
| `CHANGELOG.md` | release notes |

## Tests

`make tests` fetches three public reference samples into `tests/irl_corpus/`,
runs pytest with coverage, and removes downloaded files afterward using a shell
trap (`fetch_irl_samples.py --clean`), including on failure. CI does the same
before/after its test step.

Current local result: **222 collected — 221 passed, 1 known xfail**, **100%
branch coverage** (gate is 80%). Suite highlights:

- decoder units: peak detection, bit/byte/character grouping, parity, LRC,
  Track 1/2/3, reverse/inverted/short-preamble/noisy signals
- WAV normalization: mono/stereo, 8/16/24/32-bit PCM, malformed/compressed WAVs
- CLI: retries, overall deadline exit `124`, rate/track/verbose forwarding,
  WAV decoding
- generator: round-trips at 8000/11025/16000/22050/44100/48000 Hz, payload
  encoders, fixture validation
- PAN rules: Luhn, network prefix ranges, PAN lengths, track byte limits,
  expiry month, service code
- tools: `check_wavs` pass/fail/no-files/`--track`; `fetch_irl_samples` checksum
  mismatch, download errors, `--force`, `--clean`

### IRL corpus

```bash
make irl-fetch   # downloads public samples to tests/irl_corpus/
make irl         # reports OK/FAIL per WAV and a summary; nonzero on failure
# or:
python tests/tools/check_wavs.py path/to/swipe.wav --track 1
PYAUDIO_SQUARE_IRL_DIR=tests/irl_corpus python -m pytest tests/test_irl_samples.py
```

- Drop mono/stereo 8/16/24/32-bit PCM WAVs into `tests/irl_corpus/` (or point
  `IRL_DIR` / `PYAUDIO_SQUARE_IRL_DIR` elsewhere). Real card recordings may
  contain cardholder data: `tests/irl_corpus/` is gitignored and pruning rules
  keep it out of sdists; keep captures local.
- Public sample results: `mm-track1.wav` (Track 1) and `mm-track2.wav`
  (Track 2) decode. `nonannet_test-recording.wav` is a raw magnetic-head stereo
  96 kHz capture (not Square-reader F2F) and fails with
  `No Peaks Detected`; it is a known xfail in `test_irl_samples.py` and shows as
  `FAIL` in `make irl` (2/3 decoded).
- The external `mm-track2.wav` checksum decodes to
  `4929488398033016=09032010181100000001` down to 8 kHz (and reversed at 8 kHz);
  6 kHz fails with `Bad Parity`.

### Synthetic fixtures

`make fixtures` runs `tests/tools/make_magstripe_wav.py`, writing 17 fake 8 kHz
Aiken-biphase WAVs to `tests/fixtures/wav/`. PANs are made-up Luhn-valid test
numbers, not real cards. Tracks use ISO-style 62 leading/trailing clocking
zeros; Track 1 is 7-bit alphanumeric, Tracks 2/3 are 5-bit BCD.

## Compatibility notes

- Keep imports Python 2.7-safe (`from __future__ import print_function` or
  `absolute_import`, no f-strings, no `yield from`, no `pathlib` in package).
- Package metadata lives in `setup.cfg`/`setup.py`; `pyproject.toml` has
  setuptools build-backend requirements with Python-version markers so the
  same sdist builds on Python 2.7 (`setuptools<45`, `wheel<0.38`) and 3.9+.
- Only `get_swipe` imports PyAudio; decoder/WAV paths must stay dependency-free
  (standard `audioop`, `wave`, `array`, `itertools`).
- Version appears in `setup.cfg` and `pyaudio_square/__init__.py`; keep both in
  sync and update `CHANGELOG.md`.

## Release checklist

1. Run `make tests`, `make lint`, and `make fixtures`; confirm
   clean git status after fixture regeneration.
2. Update version in `setup.cfg` and `pyaudio_square/__init__.py`; add a
   `CHANGELOG.md` section.
3. `rm -rf dist build *.egg-info && make build`; run
   `python -m twine check dist/*`. Confirm the sdist includes tests/tools and
   fixtures but no `irl_corpus` WAVs.
4. Commit, create annotated tag `vX.Y.Z`, push `master` and tag.
5. Watch CI (Python 2.7 sdist Docker job + 3.9–3.13 matrix) pass.
6. Upload with `TWINE_USERNAME=__token__ TWINE_PASSWORD="$PYPI_TOKEN" python -m
   twine upload dist/*` and create the GitHub Release with both dist assets.
7. Verify a fresh venv install: `pyaudio-square --version`,
   `square-reader --wav tests/fixtures/wav/track2_amex_test.wav`, and the
   PyPI page.
