# HOW_TO_VERIFY — pyaudio-square

A PyAudio port of `square-reader`. Plug a Square Card Reader into the audio
input and decode a card swipe; no reader or PortAudio install is needed for the
automated checks below.

```bash
python -m pip install -e ".[dev]"   # or install PortAudio first, see README
make tests                          # coverage gate 80%
make lint
python -m build && python -m twine check dist/*
pyaudio-square --version
python -m pyaudio_square --version
```

Expect:

- `make tests` passes with branch coverage at or above 80%; no microphone or
  card reader is touched because the tests use a fake PyAudio stream.
- Every decoder stage is covered: `get_peaks`, `get_bits`, `get_bytes`,
  `bcd_chr`, `get_bcd_chars`, and `decode_swipe`, including `No Start Sentinel`,
  `No End Sentinel`, and `Bad LRC` errors.
- `pyaudio-square --version` prints `pyaudio-square 0.1.0`.
- `dist/` contains `pyaudio_square-0.1.0-py3-none-any.whl` and
  `pyaudio_square-0.1.0.tar.gz`, and `twine check dist/*` reports PASSED.
- With reader hardware attached, `pyaudio-square -v` shows diagnostics on
  stderr and the decoded `;...?` track string on stdout.
