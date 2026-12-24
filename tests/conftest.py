import atexit

import pytest

from tests import support


def pytest_configure(config):
    """Prerequisite: fetch the public IRL corpus before test collection."""
    target = support.irl_dirs()[0]
    atexit.register(support.clean_irl_corpus, target, True)
    if not support.fetch_irl_corpus(target, quiet=True):
        raise pytest.UsageError("failed to download public IRL corpus into %s" % target)


@pytest.fixture(scope="session")
def wav_gen():
    return support
