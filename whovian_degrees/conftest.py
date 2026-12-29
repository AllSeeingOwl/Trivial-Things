import pytest

import imdb_paths
import whovian_degrees_app as whovian_app


@pytest.fixture(autouse=True)
def fresh_cache_and_usage():
    """Each test starts with no remembered searches, zeroed token totals and no IMDb map."""
    whovian_app.RESULT_CACHE.clear()
    for key in whovian_app.USAGE_TOTALS:
        whovian_app.USAGE_TOTALS[key] = 0
    imdb_paths.STATE.update(map=None, status='not loaded')
    yield
