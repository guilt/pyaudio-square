import os

import pytest

from pyaudio_square import DecodeError, decode_wav

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_IRL_DIR = os.path.join(REPO_ROOT, "tests", "irl_corpus")
_env_dirs = os.environ.get("PYAUDIO_SQUARE_IRL_DIR", "")
IRL_DIRS = [p for p in _env_dirs.split(os.pathsep) if p]
if not IRL_DIRS and os.path.isdir(DEFAULT_IRL_DIR):
    IRL_DIRS = [DEFAULT_IRL_DIR]

# Public raw magnetic-head capture: not Square-reader F2F audio.
KNOWN_UNSUPPORTED = {
    "nonannet_test-recording.wav": "raw magnetic-head stereo capture, not Square F2F",
}


def _discover():
    files = []
    for folder in IRL_DIRS:
        if not os.path.isdir(folder):
            continue
        for root, dirs, names in os.walk(folder):
            dirs.sort()
            for name in sorted(names):
                if name.lower().endswith(".wav"):
                    files.append(os.path.join(root, name))
    return files


IRL_FILES = _discover()

pytestmark = pytest.mark.skipif(
    not IRL_FILES,
    reason="no IRL WAVs; set PYAUDIO_SQUARE_IRL_DIR or run make irl",
)


@pytest.mark.parametrize("path", IRL_FILES)
def test_irl_wav_decodes(path):
    name = os.path.basename(path)
    if name in KNOWN_UNSUPPORTED:
        try:
            assert decode_wav(path)
        except DecodeError as error:
            pytest.xfail("%s (%s)" % (KNOWN_UNSUPPORTED[name], error))
        return
    assert decode_wav(path)
