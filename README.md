# pyaudio-square — Square Card Reader for PyAudio

[![PyPI](https://img.shields.io/pypi/v/pyaudio-square?logo=pypi&logoColor=white)](https://pypi.org/project/pyaudio-square/)
[![GitHub](https://img.shields.io/badge/GitHub-guilt/pyaudio-square-181717?logo=github)](https://github.com/guilt/pyaudio-square)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)

A PyAudio port of `square-reader`, tested with help from volunteers. Thank you!
Plug a Square Card Reader into your audio input and read magnetic-stripe card
swipes yourself.

## Install

`pyaudio-square` depends on [PyAudio](https://pypi.org/project/PyAudio/), which
needs the PortAudio system library to build on macOS and Linux.

```bash
# macOS
brew install portaudio
python -m pip install pyaudio-square

# Debian / Ubuntu
sudo apt install portaudio19-dev
python -m pip install pyaudio-square

# Fedora
sudo dnf install portaudio-devel
python -m pip install pyaudio-square
```

Python 3.9 or newer is required. On Python 3.13+ the `audioop-lts` backport is
installed automatically because `audioop` is no longer in the standard library.

Installing from a checkout also works:

```bash
git clone https://github.com/guilt/pyaudio-square.git
cd pyaudio-square
python -m pip install -e ".[dev]"
```

## Quick start

Connect the Square Card Reader to your audio input, then swipe a card:

```bash
pyaudio-square
```

The decoded `;...?` track string is printed to stdout. To keep listening until
a swipe is read:

```bash
until pyaudio-square; do :; done
```

The older Square Card Reader worked more consistently in testing than the newer
version. Add `-v` / `--verbose` to see audio-level diagnostics on stderr while
swiping. Diagnostics never mix with the decoded output on stdout.

Other entry points:

```bash
python -m pyaudio_square
./square_reader.py          # compatibility wrapper for the original script
pyaudio-square --version
```

## Library use

```python
import pyaudio_square

audio = pyaudio_square.get_swipe(verbose=False)  # block for one swipe
track = pyaudio_square.decode_swipe(audio)
print(track)
```

The decoding helpers are available separately if you already have captured
audio bytes or want to inspect intermediate stages:

```python
import pyaudio_square

peaks = list(pyaudio_square.get_peaks(audio))
bits = list(pyaudio_square.get_bits(peaks))
data_bytes = list(pyaudio_square.get_bytes(bits))
track = "".join(pyaudio_square.get_bcd_chars(data_bytes))
```

| Helper | Purpose |
|---|---|
| `get_swipe(verbose=False)` | Record one swipe from the default input and return raw 16-bit mono audio bytes |
| `get_peaks(data)` | Find alternating signal peak distances |
| `get_bits(peaks)` | Convert peak spacing into bits using running clock peaks |
| `get_bytes(bits, width=5)` | Strip leading zeros, pack odd-parity 5-bit BCD bytes |
| `bcd_chr(byte)` | Turn one 5-bit BCD byte into its character |
| `get_bcd_chars(data_bytes)` | Validate sentinels and LRC and yield the track string |
| `decode_swipe(data)` | Run the full audio-to-track decoding pipeline |

Only `get_swipe` imports PyAudio, so the pure decoding helpers can be imported
and tested without PortAudio or a card reader attached.

## Development

```bash
python -m pip install -e ".[dev]"
make tests      # pytest with branch coverage, gate 80% (no audio hardware needed)
make lint       # ruff format + check
make build      # sdist and wheel in dist/
```

Tests replace PyAudio with a fake input stream and exercise the decoder with
constructed BCD tracks. See [HOW_TO_VERIFY.md](HOW_TO_VERIFY.md) for the short
verification checklist and [CHANGELOG.md](CHANGELOG.md) for release notes.

## Project layout

```
pyaudio_square/   __init__.py, reader.py, cli.py, __main__.py
square_reader.py  original script name, now a compatibility wrapper
tests/            decoder, CLI, and fake-audio swipe tests
```

## Feedback

Please feel free to send patches if you wish to improve this. Thanks!
