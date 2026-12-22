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
from typing import Any, Concatenate, overload

# Every cache this module made, so a test can clear them all.
_CACHES: list[dict] = []


class cached_per_run[**P, V]:  # noqa: N801 - a decorator, named as one is used
    """`get`'s result kept for the process, keyed by its arguments: all of
    a function's, and a method's less `self`, so every instance shares it.
    The command line makes a client for each manifest, so that each case
    records its own replies, and they ask the service once between them.
    A key is a request, a need, or a file.

    A descriptor, as a function is: called as a function, it keys by
    every argument; looked up through an instance, it binds `self` and
    keys by the rest. So which arguments are the key is what the function
    is, never a convention of names. Arguments are given by position, and
    a keyword argument is refused, since it would key apart from the same
    argument given by position.

    A failure raises out and is not kept, so the next ask tries again."""

    def __init__(self, get: Callable[P, V]) -> None:
        self._get = get
        self._kept: dict[tuple[Hashable, ...], V] = {}
        _CACHES.append(self._kept)
        functools.update_wrapper(self, get)

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> V:
        """Called as a function: keyed by every argument."""
        if kwargs:
            raise TypeError(f"{self.__name__} is keyed by position alone")
        return self._kept_or_got(args, args)

    @overload
    def __get__(self, instance: None, owner: type) -> "cached_per_run[P, V]": ...
    @overload
    def __get__[**Q](
        self: "cached_per_run[Concatenate[Any, Q], V]",
        instance: object,
        owner: type,
    ) -> Callable[Q, V]: ...
    def __get__(self, instance: object | None, owner: type) -> Any:
        """Looked up through an instance: `self` bound, and left out of the
        key."""
        if instance is None:
            return self

        @functools.wraps(self._get)
        def bound(*args: Any, **kwargs: Any) -> V:
            if kwargs:
                raise TypeError(f"{self.__name__} is keyed by position alone")
            return self._kept_or_got(args, (instance, *args))

        return bound

    def _kept_or_got(self, key: tuple[Any, ...], args: tuple[Any, ...]) -> V:
        if key not in self._kept:
            # The arguments as given, which `__call__` and `__get__` check
            # against `get`'s own signature; `ty` can't match a tuple to it.
            self._kept[key] = self._get(*args)  # ty: ignore[missing-argument]
        return self._kept[key]

    # Set by `update_wrapper`, from `get`.
    __name__: str


def clear() -> None:
    """Forget everything cached, as a new process would start."""
    for kept in _CACHES:
        kept.clear()
