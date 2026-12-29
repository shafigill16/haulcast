class ProviderError(Exception):
    """An outside service failed. The message is safe to show: it never holds a URL or key."""


class NoRoute(Exception):
    """The routing service works, but there is no road between the two places."""
