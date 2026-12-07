"""What `segments` holds for every title, not only the discs measured.

A title is drawn as a few segments on two sources over a short range, so
segments meet, nest, touch and repeat far more often than at random; those
are the cases the arithmetic gets wrong.
"""

from hypothesis import given
from hypothesis import strategies as st

from reelbarrow.analysis.segments import Segment, covered, own, span, units

SOURCES = st.sampled_from([1, "00001"])


@st.composite
def segments(draw) -> Segment:
    start = draw(st.integers(0, 60))
    end = draw(st.integers(start, start + 40))
    seconds = draw(st.floats(0, 100, allow_nan=False, allow_infinity=False))
    return Segment(draw(SOURCES), start, end, seconds)


titles = st.lists(segments(), max_size=5).map(tuple)
others = st.lists(titles, max_size=4)


def distinct(title: tuple[Segment, ...]) -> bool:
    """No two of a title's segments play the same units: what a disc gives,
    and what `covered` and `own` measure in the title's own units."""
    seen = set()
    for s in title:
        played = {(s.source, unit) for unit in range(s.start, s.end)}
        if played & seen:
            return False
        seen |= played
    return True


distinct_titles = titles.filter(distinct)


@given(distinct_titles, others)
def test_covered_is_at_most_the_whole(title, rest):
    assert 0 <= covered(title, rest) <= units(title)


@given(distinct_titles, others)
def test_what_others_play_and_what_is_its_own_make_the_whole(title, rest):
    assert units(own(title, rest)) + covered(title, rest) == units(title)


@given(distinct_titles, others)
def test_nothing_of_its_own_is_played_by_another(title, rest):
    assert covered(own(title, rest), rest) == 0


@given(titles, others)
def test_its_own_lies_inside_it(title, rest):
    for piece in own(title, rest):
        assert piece.start < piece.end
        assert any(
            s.source == piece.source and s.start <= piece.start and piece.end <= s.end
            for s in title
        )


@given(distinct_titles)
def test_a_title_with_no_others_is_all_its_own(title):
    assert units(own(title, [])) == units(title)
    assert covered(title, []) == 0


@given(distinct_titles)
def test_a_title_plays_all_of_itself(title):
    assert covered(title, [title]) == units(title)
    assert own(title, [title]) == ()


@given(titles, titles)
def test_a_span_lies_inside_the_whole(part, whole):
    found = span(part, whole)
    if found is None:
        assert covered(part, [whole]) == 0
        return
    first, last = found
    assert 0 <= first <= last
    total = sum(s.seconds for s in whole)
    assert last <= total * (1 + 1e-9) + 1e-9
