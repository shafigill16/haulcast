from collections.abc import Iterator
from contextlib import contextmanager


class ProviderError(Exception):
    """An outside service failed. The message is safe to show: it never holds a URL or key."""


@contextmanager
def reading(service: str) -> Iterator[None]:
    """An answer of an unexpected shape is the service's failure, not a crash of ours."""
    try:
        yield
    except (ValueError, KeyError, IndexError, TypeError):
        raise ProviderError(f"{service} sent an answer that could not be read.") from None


class NoRoute(Exception):
    """The routing service works, but there is no road between the two places."""
