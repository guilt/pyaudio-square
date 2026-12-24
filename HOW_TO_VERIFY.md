# HOW_TO_VERIFY — pyaudio-square

A PyAudio port of `square-reader`. Plug a Square Card Reader into the audio
input and decode a card swipe; no reader or PortAudio install is needed for the
automated checks below.

```bash
python -m pip install -e ".[dev]"   # or install PortAudio first, see README
make tests                          # fetch IRL corpus, pytest, remove corpus
make lint
make examples                       # regenerate 8 kHz examples/wav/*.wav
python -m build && python -m twine check dist/*
pyaudio-square --version
square-reader --version
square_reader --version
python -m pyaudio_square --version
pyaudio-square --help               # see --timeout / --retries / --rate defaults
pyaudio-square --wav examples/wav/track1_visa_test.wav
pyaudio-square --wav examples/wav/track2_visa_test.wav
pyaudio-square --wav examples/wav/track2_amex_test.wav
pyaudio-square --wav examples/wav/track1_discover_test.wav
pyaudio-square --wav examples/wav/track2_rupay_test.wav
pyaudio-square --wav examples/wav/track2_unionpay_test.wav
pyaudio-square --wav examples/wav/track3_test.wav
pyaudio-square --help               # includes --track auto|1|2|3
```

Expect:

- `make tests` passes with branch coverage at or above 80%; no microphone or
  card reader is touched because the tests use a fake PyAudio stream and the
  checked-in WAV files.
- Tests cover Track 1/2/3 decoding, decoder stages, WAV normalization
  (mono/stereo, 8/16/24/32-bit), CLI track selection/retries/timeout `124`,
  rate negotiation/fallback, `SwipeData.rate`, reversed/inverted waveforms,
  short preambles, low noise, and generator round-trips at 8000, 11025, 16000,
  22050, 44100, and 48000 Hz, plus the eight card-network fixtures. Coverage
  is 100% branch coverage (222 collected: 221 passed, 1 known raw-head xfail),
  including Luhn/network-prefix checks for every fixture PAN.
- `make examples` prints and writes 17 fake 8 kHz test tracks: Tracks 1 and 2
  for Visa, Mastercard, AmEx, Discover, RuPay, UnionPay, JCB, and Diners Club
  (`track{1,2}_<network>_test.wav`), plus the generic `track3_test.wav`.
  Examples:

  ```text
  examples/wav/track1_visa_test.wav  B4111111111111111^VISA/TEST^29121010000000000000
  examples/wav/track2_visa_test.wav  4111111111111111=2912101000000000000
  examples/wav/track2_amex_test.wav  341234567890127=2912101000000000000
  examples/wav/track2_rupay_test.wav  6070931234567897=2912101000000000000
  examples/wav/track2_unionpay_test.wav  6200001234567892=2912101000000000000
  examples/wav/track3_test.wav  0112345678901234=291210100000000000000000
  ```

  All PANs are made-up Luhn-valid test numbers, not real cards.

- `pyaudio-square --wav examples/wav/track1_visa_test.wav` prints
  `B4111111111111111^VISA/TEST^29121010000000000000`;
  `--track 1` selects Track 1 explicitly, and the wrong `--track` exits 1.
- `pyaudio-square --help` shows defaults: `--timeout 30.0`, `--retries 3`,
  `--rate` auto starting at 8000 Hz, and `--track auto`.
- `pyaudio-square --version`, `square-reader --version`, and `square_reader --version`
  all print `pyaudio-square 0.7.1`. The old root `square_reader.py` is gone.
- `dist/` contains `pyaudio_square-0.7.1-py3-none-any.whl` and
  `pyaudio_square-0.7.1.tar.gz`, and `twine check dist/*` reports PASSED. The
  sdist also builds and runs on Python 2.7 (see the CI legacy job).
- With reader hardware attached, bare `pyaudio-square` listens, retries failed
  decodes up to three times, and stops within 30 s. `pyaudio-square -v` shows
  diagnostics and sample-rate fallback messages on stderr; the decoded `;...?`
  track string is on stdout.
- Optional external data check: Major Malfunction's public
  `mm-track2.wav` from <http://www.alcrypto.co.uk/magstripe/> decodes to
  `4929488398033016=09032010181100000001` when resampled to 8 kHz or higher
  (and also when reversed at 8 kHz); 6 kHz fails with `Bad Parity` on that
  recording.

- IRL corpus checks:

  ```bash
  make irl-fetch                          # downloads 3 public samples to tests/irl_corpus
  make irl                                # reports per-file OK/FAIL and summary
  ```

  Expected with the public samples: `mm-track1.wav` (Track 1) and
  `mm-track2.wav` (Track 2) decode OK; `nonannet_test-recording.wav` is a raw
  magnetic-head stereo 96 kHz capture (not Square F2F) and reports
  `FAIL ... DecodeError: No Peaks Detected` (2/3 decoded). WAVs and
  `SOURCES.txt` in `tests/irl_corpus/` are ignored by git and pruned from sdists;
  `make tests` and CI fetch before pytest and clean up afterward.
