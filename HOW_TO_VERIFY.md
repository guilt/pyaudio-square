# HOW_TO_VERIFY — pyaudio-square

A PyAudio port of `square-reader`. Plug a Square Card Reader into the audio
input and decode a card swipe; no reader or PortAudio install is needed for the
automated checks below.

```bash
python -m pip install -e ".[dev]"   # or install PortAudio first, see README
make tests                          # coverage gate 80%
make lint
make examples                       # regenerate examples/wav/*.wav
python -m build && python -m twine check dist/*
pyaudio-square --version
python -m pyaudio_square --version
pyaudio-square --wav examples/wav/track2_visa_test.wav
pyaudio-square --wav examples/wav/track2_mastercard_test.wav
```

Expect:

- `make tests` passes with branch coverage at or above 80%; no microphone or
  card reader is touched because the tests use a fake PyAudio stream and the
  checked-in WAV files.
- Every decoder stage is covered: `get_peaks`, `get_bits`, `get_bytes`,
  `bcd_chr`, `get_bcd_chars`, `decode_swipe`, `read_wav`, and `decode_wav`,
  including `No Start Sentinel`, `No End Sentinel`, `Bad LRC`, non-WAV, and
  non-mono error paths.
- `make examples` prints and writes two fake test tracks:

  ```text
  examples/wav/track2_visa_test.wav  4111111111111111=2912101000000000000
  examples/wav/track2_mastercard_test.wav  5555555555554444=3005121345678901
  ```

- `pyaudio-square --wav examples/wav/track2_visa_test.wav` prints
  `4111111111111111=2912101000000000000`; the Mastercard test file prints
  `5555555555554444=3005121345678901`.
- `pyaudio-square --version` prints `pyaudio-square 0.2.0`.
- `dist/` contains `pyaudio_square-0.2.0-py3-none-any.whl` and
  `pyaudio_square-0.2.0.tar.gz`, and `twine check dist/*` reports PASSED. The
  sdist also builds and runs on Python 2.7 (see the CI legacy job).
- With reader hardware attached, `pyaudio-square -v` shows diagnostics on
  stderr and the decoded `;...?` track string on stdout.
- Optional external data check: Major Malfunction's public
  `mm-track2.wav` from <http://www.alcrypto.co.uk/magstripe/> decodes to
  `4929488398033016=09032010181100000001` with
  `pyaudio-square --wav mm-track2.wav`.
