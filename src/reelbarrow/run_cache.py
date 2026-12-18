"""What a run asks once and keeps for the run: `cached_per_run`.

A run of `reelbarrow plan` or `file` asks TMDB and TheDiscDB once for
each request, however many manifests ask it, and measures each file once,
however often its measurement is asked. So the executor's check before
filing asks them again without reaching a service or reading the file
again. What a run's own actions change, the library and the case folder,
is never cached.

Correct only while a run is a process: each `reelbarrow plan` or `file`
starts, plans its manifests, and exits, taking the cache with it. Were
reelbarrow a long-running service, a reply cached here would never
expire, and a source's correction would never be seen; a measurement kept
here would outlive a file rewritten in place.
"""

import functools
from collections.abc import Callable, Hashable

# Every cache this module made, so a test can clear them all.
_CACHES: list[dict] = []


def cached_per_run[C, K: Hashable, V](
    get: Callable[[C, K], V],
) -> Callable[[C, K], V]:
    """`get(self, key)`, its result kept for the process by `key` alone,
    so every instance shares it: the command line makes a client for each
    manifest, so that each case records its own replies, and they ask the
    service once between them. A key is a request, or a need. A failure
    raises out and is not kept, so the next ask tries again."""
    kept: dict[K, V] = {}
    _CACHES.append(kept)

    @functools.wraps(get)
    def cached(self: C, key: K) -> V:
        if key not in kept:
            kept[key] = get(self, key)
        return kept[key]

    return cached


def clear() -> None:
    """Forget everything cached, as a new process would start."""
    for kept in _CACHES:
        kept.clear()
