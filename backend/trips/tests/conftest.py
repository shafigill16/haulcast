import pytest
from django.core.cache import caches


@pytest.fixture(autouse=True)
def fresh_cache():
    """Forecasts and rate limits live in the cache; no test may inherit another's."""
    for cache in caches.all(initialized_only=True):
        cache.clear()
