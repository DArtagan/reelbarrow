"""A service's replies, cached for the run: `cached_per_run`.

A run of `reelbarrow plan` or `file` asks TMDB and TheDiscDB once for
each request, however many manifests ask it, and the executor's check
before filing asks them again without reaching them. What a run's own
actions change, the library and the case folder, is never cached.

Correct only while a run is a process: each `reelbarrow plan` or `file`
starts, plans its manifests, and exits, taking the cache with it. Were
reelbarrow a long-running service, a reply cached here would never
expire, and a source's correction would never be seen.
"""

import functools
from collections.abc import Callable, Mapping
from typing import Any

# Every cache this module made, so a test can clear them all.
_CACHES: list[dict] = []


def cached_per_run[C](
    get: Callable[[C, str], Mapping[str, Any]],
) -> Callable[[C, str], Mapping[str, Any]]:
    """`get(self, request)`, its reply kept for the process by `request`
    alone, so every instance shares it: the command line makes a client
    for each manifest, so that each case records its own replies, and they
    ask the service once between them. A failure raises out and is not
    kept, so the next ask tries again."""
    replies: dict[str, Mapping[str, Any]] = {}
    _CACHES.append(replies)

    @functools.wraps(get)
    def cached(self: C, request: str) -> Mapping[str, Any]:
        if request not in replies:
            replies[request] = get(self, request)
        return replies[request]

    return cached


def clear() -> None:
    """Forget every reply cached, as a new process would start."""
    for replies in _CACHES:
        replies.clear()
