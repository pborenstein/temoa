"""Shared test setup."""
import pytest

from temoa.search_log import LOG_PATH_ENV


@pytest.fixture(autouse=True, scope="session")
def isolated_search_log(tmp_path_factory):
    """Send every search log write to a temp file, never a real vault's log.

    Server lifespan and CLI both resolve the log through search_log_path(),
    which honors TEMOA_SEARCH_LOG.
    """
    path = tmp_path_factory.mktemp("search_log") / "search_log.db"
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv(LOG_PATH_ENV, str(path))
        yield path
