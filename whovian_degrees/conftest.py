import pytest

import whovian_degrees_app as whovian_app


@pytest.fixture(autouse=True)
def fresh_cache_and_usage():
    """Each test starts with no remembered searches and zeroed token totals."""
    whovian_app.RESULT_CACHE.clear()
    for key in whovian_app.USAGE_TOTALS:
        whovian_app.USAGE_TOTALS[key] = 0
    yield
