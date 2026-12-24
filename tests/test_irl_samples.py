import os

import pytest

from pyaudio_square import decode_wav

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_env_dirs = os.environ.get("PYAUDIO_SQUARE_IRL_DIR", "")
IRL_DIRS = [p for p in _env_dirs.split(os.pathsep) if p]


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
    assert decode_wav(path)
