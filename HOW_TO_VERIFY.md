# HOW_TO_VERIFY — pyaudio-square

A PyAudio port of `square-reader`. Plug a Square Card Reader into the audio
input and decode a card swipe; no reader or PortAudio install is needed for the
automated checks below.

```bash
python -m pip install -e ".[dev]"   # or install PortAudio first, see README
make tests                          # coverage gate 80%
make lint
make examples                       # regenerate 8 kHz examples/wav/*.wav
python -m build && python -m twine check dist/*
pyaudio-square --version
python -m pyaudio_square --version
pyaudio-square --help               # see --timeout / --retries / --rate defaults
pyaudio-square --wav examples/wav/track2_visa_test.wav
pyaudio-square --wav examples/wav/track2_mastercard_test.wav
```

Expect:

- `make tests` passes with branch coverage at or above 80%; no microphone or
  card reader is touched because the tests use a fake PyAudio stream and the
  checked-in WAV files.
- Tests cover decoder stages, `read_wav`/`decode_wav`, CLI retries and overall
  timeout exit `124`, rate negotiation/fallback, `SwipeData.rate`, and
  generator round-trips at 8000, 11025, 16000, 22050, 44100, and 48000 Hz.
- `make examples` prints and writes two fake 8 kHz test tracks:

  ```text
  examples/wav/track2_visa_test.wav  4111111111111111=2912101000000000000
  examples/wav/track2_mastercard_test.wav  5555555555554444=3005121345678901
  ```

- `pyaudio-square --wav examples/wav/track2_visa_test.wav` prints
  `4111111111111111=2912101000000000000`; the Mastercard test file prints
  `5555555555554444=3005121345678901`.
- `pyaudio-square --help` shows defaults: `--timeout 30.0`, `--retries 3`,
  and `--rate` auto starting at 8000 Hz.
- `pyaudio-square --version` prints `pyaudio-square 0.3.0`.
- `dist/` contains `pyaudio_square-0.3.0-py3-none-any.whl` and
  `pyaudio_square-0.3.0.tar.gz`, and `twine check dist/*` reports PASSED. The
  sdist also builds and runs on Python 2.7 (see the CI legacy job).
- With reader hardware attached, bare `pyaudio-square` listens, retries failed
  decodes up to three times, and stops within 30 s. `pyaudio-square -v` shows
  diagnostics and sample-rate fallback messages on stderr; the decoded `;...?`
  track string is on stdout.
- Optional external data check: Major Malfunction's public
  `mm-track2.wav` from <http://www.alcrypto.co.uk/magstripe/> decodes to
  `4929488398033016=09032010181100000001` when resampled to 8 kHz or higher.
  6 kHz fails on that recording.
