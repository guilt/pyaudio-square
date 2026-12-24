# Local IRL sample corpus

Drop real-world WAV recordings here for local verification. This directory is
for local files only: WAVs and `SOURCES.txt` are gitignored so recordings with
real card data are not accidentally committed.

Accepted inputs: mono or stereo PCM WAV, 8/16/24/32-bit, any sample rate
(8 kHz or higher recommended).

```bash
# Fetch public reference samples (upstream tests/ directory):
python tests/tools/fetch_irl_samples.py

# Decode and report every WAV in this directory:
make irl
# or:
python tests/tools/check_wavs.py tests/irl_corpus
python tests/tools/check_wavs.py path/to/swipe.wav --track 1

# Opt-in pytest run over the same directory:
PYAUDIO_SQUARE_IRL_DIR=tests/irl_corpus python -m pytest tests/test_irl_samples.py
```

`make tests` runs the fetch before pytest and the cleanup (`--clean`) after.

Notes:

- `mm-track1.wav` and `mm-track2.wav` from Major Malfunction are generated F2F
  reference samples; the current decoder handles both.
- `nonannet_test-recording.wav` is a raw magnetic-head stereo 96 kHz capture
  (not Square-reader F2F); it currently fails with `No Peaks Detected` and is
  useful as a real-world negative test / future raw-head processing target
  (marked as a known xfail in `tests/test_irl_samples.py`).
- Square-reader audio is expected to be F2F. Raw read-head captures may need
  additional channel selection, amplification, filtering, or different peak
  detection.
- Do not commit real card recordings; they may contain cardholder data.
