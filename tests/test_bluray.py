import json
import struct

import pytest

from reelbarrow.analysis import bluray
from reelbarrow.analysis.bluray import TICKS
from reelbarrow.analysis.segments import Segment
from reelbarrow.analysis.tools import AnalysisError

# A Blu-ray backup's files, enough for its playlists and clips to be listed.
DISC = {
    "BDMV/index.bdmv": b"INDX0200 index",
    "BDMV/MovieObject.bdmv": b"MOBJ0200 objects",
    "BDMV/PLAYLIST/00000.mpls": b"MPLS0200 feature",
    "BDMV/PLAYLIST/00001.mpls": b"MPLS0200 trailer",
    "BDMV/CLIPINF/00000.clpi": b"HDMV0200 clip",
    "BDMV/STREAM/00000.m2ts": b"\x47" * 6144,
}


@pytest.fixture
def disc(tmp_path):
    def make(name="disc", files=DISC):
        root = tmp_path / name
        for relative, data in files.items():
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_bytes(data)
        return root

    return make


def mpls(items, marks, angles=0):
    """A playlist in the MPLS layout: items as (clip, in, out) in ticks, marks
    as (type, item, time). `angles` pads each item as a multi-angle one is, so
    the reader has to step by the item's length."""
    body = b""
    for clip, start, end in items:
        item = (
            clip.encode()
            + b"M2TS"
            + b"\x00\x00"
            + b"\x00"
            + struct.pack(">II", start, end)
        )
        item += b"\x00" * (16 + 10 * angles)
        body += struct.pack(">H", len(item)) + item
    playlist = struct.pack(">IHHH", 6 + len(body), 0, len(items), 0) + body
    mark_list = b"".join(
        struct.pack(">xBHIHI", kind, item, time, 0x1011, 0)
        for kind, item, time in marks
    )
    mark_section = struct.pack(">IH", 2 + len(mark_list), len(marks)) + mark_list
    # An AppInfoPlayList, unread, sits between the header and the playlist.
    app_info = struct.pack(">I", 14) + b"\x00" * 14
    items_at = 40 + len(app_info)
    marks_at = items_at + len(playlist)
    header = b"MPLS0200" + struct.pack(">III", items_at, marks_at, 0) + b"\x00" * 20
    return header + app_info + playlist + mark_section


# A play-all of two episodes, each its own clip, with a chapter at each
# episode's start and one inside the second, and a link point that is no chapter.
PLAY_ALL = mpls(
    [("00001", 900 * TICKS, 2100 * TICKS), ("00002", 900 * TICKS, 2400 * TICKS)],
    [
        (1, 0, 900 * TICKS),
        (1, 1, 900 * TICKS),
        (2, 1, 1000 * TICKS),
        (1, 1, 1500 * TICKS),
    ],
)


def test_a_playlist_is_its_clips_in_order():
    playlist = bluray.parse_mpls("00800.mpls", PLAY_ALL)
    assert playlist == bluray.Playlist(
        "00800.mpls",
        (
            Segment("00001", 900 * TICKS, 2100 * TICKS, 1200.0),
            Segment("00002", 900 * TICKS, 2400 * TICKS, 1500.0),
        ),
        ((0, 900 * TICKS), (1, 900 * TICKS), (1, 1500 * TICKS)),
    )
    assert playlist.duration == 2700.0
    assert playlist.item_starts == (0.0, 1200.0)
    assert playlist.chapter_starts == (0.0, 1200.0, 1800.0)


def test_a_long_item_is_stepped_over_by_its_length():
    playlist = bluray.parse_mpls(
        "00001.mpls", mpls([("00001", 0, TICKS), ("00002", 0, 2 * TICKS)], [], angles=3)
    )
    assert [item.source for item in playlist.items] == ["00001", "00002"]
    assert playlist.chapter_starts == ()


def test_a_mark_past_the_last_item_is_dropped():
    playlist = bluray.parse_mpls(
        "00001.mpls", mpls([("00001", 0, TICKS)], [(1, 0, 0), (1, 5, 0)])
    )
    assert playlist.chapter_starts == (0.0,)


def test_not_a_playlist():
    with pytest.raises(AnalysisError, match="not a playlist"):
        bluray.parse_mpls("index.bdmv", b"INDX0200 index")


def test_a_truncated_playlist():
    with pytest.raises(AnalysisError, match="not a playlist this reads"):
        bluray.parse_mpls("00800.mpls", PLAY_ALL[:60])


def test_every_playlist_of_a_copy(disc):
    root = disc()
    (root / "BDMV/PLAYLIST/00000.mpls").write_bytes(PLAY_ALL)
    (root / "BDMV/PLAYLIST/00001.mpls").write_bytes(mpls([("00001", 0, TICKS)], []))
    (root / "BDMV/PLAYLIST/notes.txt").write_bytes(b"not a playlist")
    assert [p.name for p in bluray.playlists(root)] == ["00000.mpls", "00001.mpls"]


def test_no_playlists_is_refused(tmp_path):
    with pytest.raises(AnalysisError, match="PLAYLIST"):
        bluray.playlists(tmp_path)


def clpi(*streams, packets=8, span=(0, TICKS), sequences=1, time_bases=1):
    """Clip information as far as a backup is read: its source packet count,
    its one STC sequence's presentation start and end, and a CPI holding an
    EP map, each stream as (PID, type, entry points in 45 kHz ticks). An
    entry point is split as the format does, bits 32-19 of its 90 kHz time
    in a coarse entry and 19-9 in a fine one."""
    entries, tables = b"", []
    for pid, kind, points in streams:
        coarse, fine = [], []
        for point in points:
            pts = 2 * point
            high = (pts >> 19) & 0x3FFF
            if not coarse or coarse[-1][1] != high:
                coarse.append((len(fine), high))
            fine.append((pts >> 9) & 0x7FF)
        table = struct.pack(">I", 4 + 8 * len(coarse))
        table += b"".join(
            struct.pack(">II", first << 14 | high, 0) for first, high in coarse
        )
        table += b"".join(struct.pack(">I", value << 17) for value in fine)
        tables.append((pid, kind, len(coarse), len(fine), table))
    offset = 2 + 12 * len(tables)
    body = b""
    for pid, kind, coarse_count, fine_count, table in tables:
        packed = kind << 34 | coarse_count << 18 | fine_count
        entries += struct.pack(">H", pid) + packed.to_bytes(6, "big")
        entries += struct.pack(">I", offset + len(body))
        body += table
    ep_map = bytes([0, len(tables)]) + entries + body
    cpi = struct.pack(">IH", 2 + len(ep_map), 1) + ep_map if streams else bytes(4)
    # The ClipInfo, as far as its packet count at 56; then the SequenceInfo:
    # its length, a reserved byte, its ATC sequences, the first's SPN, its STC
    # sequences, and the first's PID, SPN and presentation start and end.
    sequences_at, cpi_at = 64, 96
    header = b"HDMV0200" + struct.pack(">III", sequences_at, 0, cpi_at)
    header = header.ljust(56, b"\0") + struct.pack(">I", packets)
    sequence = struct.pack(
        ">IBBIBBHIII", 0, 0, sequences, 0, time_bases, 0, 0x1001, 0, *span
    )
    return (header.ljust(sequences_at, b"\0") + sequence).ljust(cpi_at, b"\0") + cpi


# Entry points that cross coarse entries: 2**18 ticks apart in the coarse bits.
POINTS = (0, 256 * 10, 3 * 2**18 + 512, 2**20 + 256, 2**31 + 2**18)


def test_a_clips_information():
    data = clpi((0x1011, 1, POINTS), packets=9000, span=(TICKS, 5 * TICKS))
    assert bluray.parse_clpi("00349", data) == bluray.Clip(
        "00349", 9000, (TICKS, 5 * TICKS), POINTS
    )


def test_the_video_stream_is_read_whatever_comes_first():
    data = clpi((0x1100, 3, (0, 512)), (0x1011, 1, POINTS))
    assert bluray.parse_clpi("00349", data).entry_points == POINTS


def test_a_clip_without_a_cpi_has_no_entry_points():
    assert bluray.parse_clpi("00001", clpi()).entry_points == ()


def test_a_clip_of_two_time_bases_is_refused():
    """No one pair of times spans it; none of our backups' clips has two."""
    with pytest.raises(AnalysisError, match="more than one time base"):
        bluray.parse_clpi("00001", clpi((0x1011, 1, POINTS), time_bases=2))


def test_not_clip_information():
    with pytest.raises(AnalysisError, match="not clip information"):
        bluray.parse_clpi("00001", b"MPLS0200")


def test_truncated_clip_information():
    with pytest.raises(AnalysisError, match="not clip information this reads"):
        bluray.parse_clpi("00001", clpi((0x1011, 1, POINTS))[:100])


def test_every_clip_of_a_copy(disc):
    root = disc()
    (root / "BDMV/CLIPINF/00000.clpi").write_bytes(clpi((0x1011, 1, (0,))))
    assert list(bluray.clips(root)) == ["00000"]


def test_a_clip_absent_or_cut_short_is_said(disc):
    """A backup stopped part way has every `.clpi`, and not every `.m2ts`: the
    one it stopped in is short, and those after it absent."""
    root = disc()
    stream = root / "BDMV/STREAM"
    stream.mkdir(parents=True, exist_ok=True)
    clips = [
        bluray.Clip(name, 2, (0, TICKS), ())
        for name in ("00007", "00008", "00009", "00010")
    ]
    (stream / "00007.m2ts").write_bytes(bytes(2 * bluray.PACKET))
    (stream / "00008.m2ts").write_bytes(bytes(2 * bluray.PACKET - 1))
    (stream / "00010.M2TS").write_bytes(bytes(2 * bluray.PACKET))
    assert bluray.short(root, clips) == ["00008", "00009"]
    assert bluray.short(root / "nowhere", clips) == [c.name for c in clips]


def test_no_clips_is_refused(tmp_path):
    with pytest.raises(AnalysisError, match="CLIPINF"):
        bluray.clips(tmp_path)


# A featurette of 442 s on clip 00349 from 11.651 s, its keyframes about a
# second apart, and a 4.5 s title card on clip 00351 after it.
START = int(11.651 * TICKS)
FEATURETTE = Segment("00349", START, START + 442 * TICKS, 442.0)
CARD = Segment("00351", START, START + int(4.5 * TICKS), 4.5)
CLIPS = {
    "00349": bluray.Clip(
        "00349",
        1,
        (FEATURETTE.start, FEATURETTE.end),
        tuple(START + k * TICKS for k in range(443)),
    ),
    "00351": bluray.Clip(
        "00351",
        1,
        (CARD.start, CARD.end),
        (START, START + 2 * TICKS, START + int(3.9 * TICKS)),
    ),
}


def backup(*playlists, clips=CLIPS):
    return bluray.Backup(clips=clips, playlists=playlists)


def stub(at):
    """A chapter `at` seconds before the end of the title card."""
    return (1, CARD.end - int(at * TICKS))


def test_a_playlist_without_a_late_chapter_comes_out_whole():
    playlist = bluray.Playlist("01223.mpls", (FEATURETTE,), ((0, START),))
    assert backup(playlist).handbrake_duration(playlist) == 442.0


def test_a_stub_chapter_cuts_the_encode_at_the_keyframe_before_it():
    playlist = bluray.Playlist(
        "01227.mpls", (FEATURETTE, CARD), ((0, START), stub(0.25))
    )
    assert backup(playlist).handbrake_duration(playlist) == pytest.approx(
        442 + 3.9, abs=1e-4
    )


def test_a_chapter_counts_as_late_within_a_second_and_a_half():
    late = bluray.Playlist("x.mpls", (FEATURETTE, CARD), ((0, START), stub(1.49)))
    on_time = bluray.Playlist("y.mpls", (FEATURETTE, CARD), ((0, START), stub(1.5)))
    disc = backup(late, on_time)
    assert disc.handbrake_duration(late) == pytest.approx(442 + 2, abs=1e-4)
    assert disc.handbrake_duration(on_time) == pytest.approx(446.5)


def test_a_mark_before_any_entry_point_cuts_at_its_item():
    clips = {**CLIPS, "00351": bluray.Clip("00351", 1, (CARD.start, CARD.end), ())}
    playlist = bluray.Playlist("x.mpls", (FEATURETTE, CARD), ((0, START), stub(0.25)))
    assert backup(playlist, clips=clips).handbrake_duration(playlist) == pytest.approx(
        442.0
    )


def test_a_backup_playing_a_clip_without_its_information_is_refused():
    playlist = bluray.Playlist("x.mpls", (FEATURETTE, CARD), ((0, START), stub(0.25)))
    with pytest.raises(AnalysisError, match=r"00351, which has no \.clpi"):
        backup(playlist, clips={"00349": CLIPS["00349"]})


def test_a_play_item_plays_its_clip_whole_only_to_the_tick():
    """One a frame short is a menu transition's; a stretch of it, a menu
    loop's."""
    disc = backup()
    assert disc.plays_whole(FEATURETTE)
    frame_short = Segment("00349", START, FEATURETTE.end - 1876, 441.96)
    assert not disc.plays_whole(frame_short)
    assert not disc.plays_whole(Segment("00349", START, START + 5 * TICKS, 5.0))


def test_a_backup_from_its_folder(disc):
    root = disc()
    (root / "BDMV/PLAYLIST/00000.mpls").write_bytes(
        mpls([("00000", TICKS, 3 * TICKS)], [(1, 0, TICKS)])
    )
    (root / "BDMV/PLAYLIST/00001.mpls").write_bytes(
        mpls([("00000", TICKS, 2 * TICKS)], [])
    )
    (root / "BDMV/CLIPINF/00000.clpi").write_bytes(
        clpi((0x1011, 1, (TICKS,)), packets=32, span=(TICKS, 3 * TICKS))
    )
    found = bluray.Backup.from_folder(root)
    assert list(found.clips) == ["00000"]
    whole, part = found.playlists
    assert found.plays_whole(whole.items[0])
    assert not found.plays_whole(part.items[0])
    assert found.handbrake_duration(whole) == 2.0


def identified(*tracks: dict, playlist: bool = True) -> bytes:
    properties = {"playlist": True} if playlist else {}
    return json.dumps(
        {"container": {"properties": properties}, "tracks": list(tracks)}
    ).encode()


def test_a_playlists_tracks_are_named_as_a_transcodes_are():
    """The Polar Express's feature (00000.mpls), as mkvmerge 92 gives it."""
    found = bluray.parse_tracks(
        identified(
            {"type": "video", "codec": "VC-1", "properties": {}},
            {
                "type": "audio",
                "codec": "AC-3",
                "properties": {"language": "eng", "audio_channels": 6},
            },
            {
                "type": "subtitles",
                "codec": "HDMV PGS",
                "properties": {"language": "fre"},
            },
        )
    )
    assert found == [
        bluray.Track("audio", "AC-3", "eng", 6),
        bluray.Track("subtitles", "hdmv_pgs_subtitle", "fre", None),
    ]


@pytest.mark.parametrize(
    ("output", "why"),
    [
        (b"not JSON", "not understood"),
        (identified(playlist=False), "as a playlist"),
        (
            identified({"type": "audio", "codec": "DTS", "properties": {}}),
            "no channels",
        ),
    ],
)
def test_tracks_not_read_are_said_so(output, why):
    with pytest.raises(AnalysisError, match=why):
        bluray.parse_tracks(output)
