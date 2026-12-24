import os

import pytest

from pyaudio_square import DecodeError, decode_wav
from tests import support

# Public raw magnetic-head capture: not Square-reader F2F audio.
KNOWN_UNSUPPORTED = {
    "nonannet_test-recording.wav": "raw magnetic-head stereo capture, not Square F2F",
}

IRL_FILES = support.discover_irl_wavs()

pytestmark = pytest.mark.skipif(
    not IRL_FILES,
    reason="no IRL WAVs; set PYAUDIO_SQUARE_IRL_DIR or place WAVs in tests/irl_corpus",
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
