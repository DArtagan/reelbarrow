"""Measure: the analysis, each of its files and folders measured.

The planner's first stage. It needs every measurement of the listing
(`needs.measurements`), whichever stage reads it, so a case holds every
measurement whatever stage its plan stops at, and a rule added later finds
them recorded. The gatherer answers them from earlier cases where the file
is unchanged, and measures the rest.

Its value is the analysis measured (`analyse.Measured`), the form every
later stage reads: each video with its measurements joined, each raw folder with
its disc. A transcode is a copy only where every measurement of it was
made, since classify, pairing, and the subtitle flags each read one, and a
copy half measured would pass a check it can't. So any failure among them
makes it `Unmeasured`, saying the first, as the analysis said before the
measurements were needs. A raw MKV is paired by its probe alone.

A case upgraded from schema 2 can record subtitle counts as not taken,
where the reelbarrow that planned it didn't take them. `Measured` holds
them as the analysis did then, None, and the rule that reads them fails
its check, so an old case replays as it was planned.
"""

from reelbarrow.analyse import (
    SCHEMA,
    Analysis,
    File,
    Folder,
    Measured,
    MeasuredFile,
    MeasuredFolder,
    MeasuredRawFolder,
    Probed,
    RawFolder,
    Read,
    Streams,
    Tracks,
    Unmeasured,
    Video,
)
from reelbarrow.model import Answer, Step
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    StreamHashes,
    SubtitleTracks,
    VideoProbe,
    measurements,
)


def measure(analysis: Analysis, answers: Answers) -> Step[Measured | None]:
    """`analysis` with every measurement of it joined in; None, with the
    measurements it needs, until every one is answered."""
    needed = answers.missing(measurements(analysis))
    if needed:
        return Step(None, needs=needed)
    completed = None
    if analysis.completed is not None:
        completed = _folder(analysis.completed, answers, transcodes=True)
    raw = [
        MeasuredRawFolder(
            **dict(_folder(folder, answers, transcodes=False)),
            found=folder.found,
            disc=answers[DiscStructure(folder.path, folder.contents)].disc,
        )
        for folder in analysis.raw
    ]
    return Step(
        Measured(
            source=analysis.source,
            id=analysis.id,
            completed=completed,
            raw=raw,
            missing=analysis.missing,
            unreadable=analysis.unreadable,
        )
    )


def split(measured: Measured, version: int) -> tuple[Analysis, list[Answer]]:
    """The analysis `measured` was joined from, and an answer to each
    measurement of it, made at `version`: the inverse of `measure`, so
    `measure(*split(measured))` is `measured` again.

    A case of schema 2 recorded its analysis in this form, so its upgrade
    reads it so (`case`); and a test varies a case's measurements by
    changing `Case.measured`.

    A video that couldn't be measured gives every measurement of it the
    same failure. A transcode's subtitles not taken give `None`; its
    streams not hashed, as a case from before they were has them, give no
    answer, so planning it asks them."""
    answers: list[Answer] = []

    def listed(folder: MeasuredFolder, *, transcodes: bool) -> Folder:
        for file in folder.files:
            if file.video is None:
                continue
            key = (file.path, file.size, file.mtime)
            video = file.video
            if isinstance(video, Unmeasured):
                answers.append(VideoProbe(*key).made(video, version))
                if transcodes:
                    answers.append(StreamHashes(*key).made(video, version))
                    answers.append(SubtitleTracks(*key).made(video, version))
                continue
            probed = Probed(
                duration=video.duration,
                video_duration=video.video_duration,
                chapters=video.chapters,
            )
            answers.append(VideoProbe(*key).made(probed, version))
            if transcodes:
                if video.streams is not None:
                    streams = Streams(streams=video.streams)
                    answers.append(StreamHashes(*key).made(streams, version))
                tracks = (
                    None
                    if video.subtitles is None
                    else Tracks(subtitles=video.subtitles)
                )
                answers.append(SubtitleTracks(*key).made(tracks, version))
        return Folder(
            path=folder.path,
            mtime=folder.mtime,
            folders=folder.folders,
            files=[File(path=f.path, mtime=f.mtime, size=f.size) for f in folder.files],
        )

    completed = None
    if measured.completed is not None:
        completed = listed(measured.completed, transcodes=True)
    raw = []
    for folder in measured.raw:
        found = RawFolder(**dict(listed(folder, transcodes=False)), found=folder.found)
        answers.append(
            DiscStructure(found.path, found.contents).made(
                Read(disc=folder.disc), version
            )
        )
        raw.append(found)
    analysis = Analysis(
        schema=SCHEMA,
        source=measured.source,
        id=measured.id,
        completed=completed,
        raw=raw,
        missing=measured.missing,
        unreadable=measured.unreadable,
    )
    return analysis, answers


def _folder(folder: Folder, answers: Answers, *, transcodes: bool) -> MeasuredFolder:
    return MeasuredFolder(
        path=folder.path,
        mtime=folder.mtime,
        folders=folder.folders,
        files=[_file(file, answers, transcodes=transcodes) for file in folder.files],
    )


def _file(file: File, answers: Answers, *, transcodes: bool) -> MeasuredFile:
    video = None
    if file.is_video:
        key = (file.path, file.size, file.mtime)
        probed = answers[VideoProbe(*key)]
        if transcodes:
            video = _transcode(
                probed, answers[SubtitleTracks(*key)], answers[StreamHashes(*key)]
            )
        else:
            video = _raw(probed)
    return MeasuredFile(path=file.path, mtime=file.mtime, size=file.size, video=video)


def _transcode(
    probed: Probed | Unmeasured,
    tracks: Tracks | Unmeasured | None,
    streams: Streams | Unmeasured,
) -> Video | Unmeasured:
    """A transcode's measurements, or the first that failed, in the order
    they were once taken in one pass: its probe, its subtitles, its video
    stream's length, and its streams' hashes."""
    if isinstance(probed, Unmeasured):
        return probed
    if isinstance(tracks, Unmeasured):
        return tracks
    if probed.video_unread is not None:
        return Unmeasured(error=probed.video_unread)
    if isinstance(streams, Unmeasured):
        return streams
    return Video(
        duration=probed.duration,
        video_duration=probed.video_duration,
        chapters=probed.chapters,
        subtitles=None if tracks is None else tracks.subtitles,
        streams=streams.streams,
    )


def _raw(probed: Probed | Unmeasured) -> Video | Unmeasured:
    """A raw MKV's measurements: its probe alone, which pairing reads. Its
    video stream's length isn't read, so not being able to doesn't fail
    it."""
    if isinstance(probed, Unmeasured):
        return probed
    return Video(duration=probed.duration, chapters=probed.chapters)
