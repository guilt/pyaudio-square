# Developing pyaudio-square

Contributor and maintainer guide: local workflow, repository layout, tests,
IRL corpus, compatibility, and release process. For user-facing usage see the
[README](README.md).

## Quick commands

```bash
python -m pip install -e ".[dev]"
make tests        # fetch public IRL corpus, pytest + coverage, remove corpus
make lint         # ruff format + check
make fixtures     # regenerate tests/fixtures/wav/*.wav
make irl          # fetch public corpus, run test_irl_samples.py, clean up
make build        # build sdist + wheel into dist/
```

`make tests` and `make irl` need network access for the public IRL corpus
prerequisite (handled by `tests/conftest.py`).

## Requirements

- Runtime: Python 2.7 or Python 3.5+ from one codebase; PyAudio + PortAudio for
  live capture. Python 2.7 installs PyAudio 0.2.11 via environment markers;
  Python 3.13+ installs `audioop-lts` because `audioop` was removed.
- Development tools target Python 3.9+ (`dev` extra / Pipfile): pytest,
  pytest-cov, coverage, ruff, build, twine.
- No card reader is needed for tests: PyAudio is replaced with a fake input
  stream and WAV decoding is tested directly.

## Project layout

| Path | Responsibility |
|---|---|
| `pyaudio_square/reader.py` | capture (`get_swipe`), peak/bit/byte/character decoding, Track 1/2/3 selection, `SwipeData`/`SwipeTimeout`/`DecodeError` |
| `pyaudio_square/wav.py` | PCM WAV normalization (mono/stereo, 8/16/24/32-bit → mono 16-bit) and `decode_wav` |
| `pyaudio_square/cli.py`, `__main__.py` | CLI flags/retries/timeout/rate/track; `pyaudio-square`, `square-reader`, `square_reader` entry points |
| `tests/test_*.py` | pytest suite (`reader`, `cli`, `wav`, `generator`, `pan_rules`, `corpus`, `irl_samples`) |
| `tests/support.py` | shared fixture data/builders, synthetic Track 1/2/3 WAV generator (`python -m tests.support`), public corpus fetch/clean helpers |
| `tests/conftest.py` | session `wav_gen` fixture; downloads public IRL corpus before collection and removes downloaded files at exit |
| `tests/fixtures/wav/` | 17 checked-in synthetic 8 kHz F2F WAVs: Track 1/2 for Visa, Mastercard, AmEx, Discover, RuPay, UnionPay, JCB, Diners Club + Track 3 |
| `tests/irl_corpus/` | gitignored local/public IRL corpus drop folder (`README.md` tracked) |
| `setup.cfg`, `setup.py`, `pyproject.toml` | package metadata/tool config with Python 2.7–compatible sdist build |
| `Makefile`, `.github/workflows/ci.yml` | local tasks and CI matrix (Python 2.7 sdist + Docker, 3.9–3.13) |
| `CHANGELOG.md` | release notes |

## Tests

Before collection, `tests/conftest.py` (`pytest_configure`) downloads three
public reference samples into `tests/irl_corpus/`; at process exit it removes
only those downloaded files (`SOURCES.txt` included), leaving any custom local
WAVs untouched. `make tests` simply runs pytest with coverage; there are no
standalone corpus shell scripts to orchestrate.

Current local result: **219 collected — 218 passed, 1 known xfail**, **100%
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
- corpus helpers: download, checksum mismatch, offline errors, force re-fetch,
  custom-file-safe cleanup, nested WAV discovery

### IRL corpus

```bash
make irl         # downloads public samples, runs test_irl_samples.py, cleans up
PYAUDIO_SQUARE_IRL_DIR=tests/irl_corpus python -m pytest tests/test_irl_samples.py
```

- Drop mono/stereo 8/16/24/32-bit PCM WAVs into `tests/irl_corpus/` (or point
  `PYAUDIO_SQUARE_IRL_DIR` elsewhere). Every discovered WAV becomes a pytest
  parameter. Real card recordings may contain cardholder data:
  `tests/irl_corpus/` is gitignored and pruned from sdists; keep captures local.
- Public sample results: `mm-track1.wav` (Track 1) and `mm-track2.wav`
  (Track 2) decode. `nonannet_test-recording.wav` is a raw magnetic-head stereo
  96 kHz capture (not Square-reader F2F) and fails with `No Peaks Detected`; it
  is marked as a known xfail in `test_irl_samples.py`.
- The external `mm-track2.wav` sample decodes to
  `4929488398033016=09032010181100000001` down to 8 kHz (and reversed at 8 kHz);
  6 kHz fails with `Bad Parity`.

### Synthetic fixtures

`make fixtures` runs `python -m tests.support --outdir tests/fixtures/wav`,
writing 17 fake 8 kHz Aiken-biphase WAVs. PANs are made-up Luhn-valid test
numbers, not real cards. Tracks use ISO-style 62 leading/trailing clocking
zeros; Track 1 is 7-bit alphanumeric, Tracks 2/3 are 5-bit BCD.

## Compatibility notes

- Keep imports Python 2.7-safe (`from __future__ import print_function` or
  `absolute_import`, no f-strings, no `yield from`, no `pathlib` in package).
- Package metadata lives in `setup.cfg`/`setup.py`; `pyproject.toml` holds
  setuptools build-backend requirements with Python-version markers so the
  same sdist builds on Python 2.7 (`setuptools<45`, `wheel<0.38`) and 3.9+.
- Only `get_swipe` imports PyAudio; decoder/WAV paths stay dependency-free
  (standard `audioop`, `wave`, `array`, `itertools`).
- Version appears in `setup.cfg` and `pyaudio_square/__init__.py`; keep both in
  sync and update `CHANGELOG.md`.

## Release checklist

1. Run `make tests`, `make lint`, and `make fixtures`; confirm clean git status
   after fixture regeneration.
2. Update version in `setup.cfg` and `pyaudio_square/__init__.py`; add a
   `CHANGELOG.md` section.
3. `rm -rf dist build *.egg-info && make build`; run
   `python -m twine check dist/*`. Confirm the sdist includes `tests/support.py` and fixtures,
   and contains no IRL corpus WAVs.
4. Commit, create annotated tag `vX.Y.Z`, push `master` and tag.
5. Watch CI (Python 2.7 sdist Docker job + 3.9–3.13 matrix) pass.
6. Upload with `TWINE_USERNAME=__token__ TWINE_PASSWORD="$PYPI_TOKEN" python -m
   twine upload dist/*` and create the GitHub Release with both dist assets.
7. Verify a fresh venv install: `pyaudio-square --version`,
   `square-reader --wav tests/fixtures/wav/track2_amex_test.wav`, and the
   PyPI page.
