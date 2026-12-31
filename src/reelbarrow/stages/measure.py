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
    Analysis,
    Events,
    File,
    Folder,
    Measured,
    MeasuredFile,
    MeasuredFolder,
    MeasuredRawFolder,
    Probed,
    Streams,
    Unmeasured,
    Video,
)
from reelbarrow.model import Step
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    StreamHashes,
    SubtitleEvents,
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
                probed, answers[SubtitleEvents(*key)], answers[StreamHashes(*key)]
            )
        else:
            video = _raw(probed)
    return MeasuredFile(path=file.path, mtime=file.mtime, size=file.size, video=video)


def _transcode(
    probed: Probed | Unmeasured,
    events: Events | Unmeasured | None,
    streams: Streams | Unmeasured,
) -> Video | Unmeasured:
    """A transcode's measurements, or the first that failed, in the order
    they were once taken in one pass: its probe, its subtitles, its video
    stream's length, and its streams' hashes."""
    if isinstance(probed, Unmeasured):
        return probed
    if isinstance(events, Unmeasured):
        return events
    counted = None if events is None else events.events
    listed = None if probed.subtitles is None else len(probed.subtitles)
    if counted is not None and len(counted) != listed:
        return Unmeasured(
            error=f"{listed} subtitle tracks, but events counted for {len(counted)}"
        )
    if probed.video_unread is not None:
        return Unmeasured(error=probed.video_unread)
    if isinstance(streams, Unmeasured):
        return streams
    return Video.of(probed, subtitle_events=counted, streams=streams)


def _raw(probed: Probed | Unmeasured) -> Video | Unmeasured:
    """A raw MKV's measurements: its probe alone, which pairing reads. Its
    video stream's length isn't read by any rule, so not being able to read
    it doesn't fail it."""
    return probed if isinstance(probed, Unmeasured) else Video.of(probed)
