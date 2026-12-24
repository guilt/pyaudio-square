import pytest

from tests.tools import make_magstripe_wav


@pytest.fixture(scope="session")
def wav_gen():
    return make_magstripe_wav
