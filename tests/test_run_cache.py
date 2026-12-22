"""`cached_per_run`: a function keyed by every argument, a method by
every argument but `self`, and both forgotten by `clear`."""

from typing import TYPE_CHECKING, cast

import pytest

from reelbarrow import run_cache
from reelbarrow.run_cache import cached_per_run

if TYPE_CHECKING:
    from types import FunctionType

calls: list[tuple] = []


@cached_per_run
def compared(one: str, other: str) -> str:
    calls.append((one, other))
    return f"{one}~{other}"


class Client:
    def __init__(self, name: str) -> None:
        self.name = name

    @cached_per_run
    def get(self, request: str) -> str:
        calls.append((self.name, request))
        return f"{self.name}'s reply to {request}"


@pytest.fixture(autouse=True)
def fresh():
    calls.clear()


def test_a_function_is_keyed_by_every_argument():
    assert compared("a", "b") == "a~b"
    assert compared("a", "c") == "a~c"
    assert compared("a", "b") == "a~b"
    assert calls == [("a", "b"), ("a", "c")]


def test_a_methods_instances_share_it_keyed_by_all_but_self():
    """The first instance to ask is the one asked: the command line's
    clients, one a manifest, ask a service once between them."""
    assert Client("first").get("movie/1") == "first's reply to movie/1"
    assert Client("second").get("movie/1") == "first's reply to movie/1"
    assert Client("second").get("movie/2") == "second's reply to movie/2"
    assert calls == [("first", "movie/1"), ("second", "movie/2")]


def test_clear_forgets_it_as_a_new_run_would():
    compared("a", "b")
    run_cache.clear()
    compared("a", "b")
    assert calls == [("a", "b"), ("a", "b")]


def test_a_failure_is_not_kept():
    failing = iter([ValueError("down"), "up"])

    @cached_per_run
    def asked(request: str) -> str:
        found = next(failing)
        if isinstance(found, Exception):
            raise found
        return found

    with pytest.raises(ValueError, match="down"):
        asked("x")
    assert asked("x") == "up"


def test_a_keyword_argument_is_refused():
    with pytest.raises(TypeError, match="keyed by position alone"):
        compared("a", other="b")
    with pytest.raises(TypeError, match="keyed by position alone"):
        Client("first").get(request="movie/1")


def test_it_keeps_the_name_of_what_it_wraps():
    """So a traceback, and a profile, name the function itself."""
    assert compared.__name__ == "compared"
    # A method bound through it is a plain function, which its type, a
    # callable of the method's signature, doesn't say.
    bound = cast("FunctionType", Client("first").get)
    assert bound.__name__ == "get"
