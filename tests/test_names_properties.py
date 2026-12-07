"""What `names` holds for any title a provider could give, not only the ones
met: whatever comes back, the share and its Windows clients can hold."""

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from reelbarrow.names import ASCII_END, MAX_BYTES, UnwritableName, component, fold

# Any text, and text weighted to what titles hold and the folding must handle:
# the characters SMB refuses, dots and spaces at the ends, and letters above
# ASCII.
TRICKY = st.sampled_from([*':/\\"*?<>|. \t\n', "Æ", "é", "—", "…", "☃", "ß"])
texts = st.one_of(
    st.text(),
    st.lists(st.one_of(TRICKY, st.characters()), max_size=30).map("".join),
)


@given(texts)
def test_a_folded_name_is_printable_ascii(text):
    assert all(0x20 <= ord(c) < ASCII_END for c in fold(text))


@given(texts)
@example("Thor: Ragnarok")
def test_a_folded_name_holds_nothing_smb_refuses(text):
    assert not set(fold(text)) & set(':/\\"*?<>|')


@given(texts)
def test_a_folded_name_has_its_spaces_collapsed(text):
    name = fold(text)
    assert name == name.strip()
    assert "  " not in name


@given(texts)
def test_folding_twice_changes_nothing(text):
    assert fold(fold(text)) == fold(text)


@given(texts)
@example("...")
@example(". .")
@example("x" * 300)
def test_a_component_is_one_the_share_can_hold_or_refused(text):
    try:
        name = component(text)
    except UnwritableName:
        return
    assert name not in ("", ".", "..")
    # Windows would drop either, so two names could meet as one.
    assert not name.endswith((".", " "))
    assert "/" not in name
    assert len(name.encode()) <= MAX_BYTES


@given(texts)
def test_a_component_is_its_own_component(text):
    try:
        name = component(text)
    except UnwritableName:
        return
    assert component(name) == name


@pytest.mark.parametrize("text", ["", " ", "...", "*?", "☃"])
def test_a_title_with_nothing_writable_is_refused(text):
    with pytest.raises(UnwritableName):
        component(text)
