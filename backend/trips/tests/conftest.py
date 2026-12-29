import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def fresh_cache():
    """Forecasts and rate limits live in the cache; no test may inherit another's."""
    cache.clear()
