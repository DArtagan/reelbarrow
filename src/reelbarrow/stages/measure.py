"""Measure: the analysis, each of its files and folders measured.

The planner's first stage. It needs every measurement of the listing
(`needs.measurements`), whichever stage reads it, so a case holds every
measurement whatever stage its plan stops at, and a rule added later finds
them recorded. The gatherer answers them from earlier cases where the file
is unchanged, and measures the rest.

Its value is the analysis measured (`analyse.Measured`), the form every
later stage reads: each video with its measurements joined, each raw folder with
its disc. A transcode is a copy only where every measurement of it was
made, since classify and the subtitle flags read one, and pairing the other,
and a copy half measured would pass a check it can't. So any failure among them
makes it `Unmeasured`, saying the first, as the analysis said before the
measurements were needs. A raw MKV is paired by its properties alone.

A case upgraded from an older schema can lack a part: subtitle events not
counted, or how a video is encoded. The rule that reads it fails its check.
"""

from reelbarrow.analyse import (
    Analysis,
    File,
    Folder,
    Measured,
    MeasuredFile,
    MeasuredFolder,
    MeasuredRawFolder,
    Packets,
    Properties,
    Unmeasured,
    Video,
)
from reelbarrow.model import Step
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    VideoPackets,
    VideoProperties,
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
        properties = answers[VideoProperties(*key)]
        if transcodes:
            video = _transcode(properties, answers[VideoPackets(*key)])
        else:
            video = _raw(properties)
    return MeasuredFile(path=file.path, mtime=file.mtime, size=file.size, video=video)


def _transcode(
    properties: Properties | Unmeasured, packets: Packets | Unmeasured
) -> Video | Unmeasured:
    """A transcode's measurements, or the first that failed: its properties,
    its video stream's length among them, and its packets."""
    if isinstance(properties, Unmeasured):
        return properties
    if properties.video_unread is not None:
        return Unmeasured(error=properties.video_unread)
    if isinstance(packets, Unmeasured):
        return packets
    try:
        return Video.of(properties, packets)
    except ValueError as error:
        # The two list different subtitle tracks.
        return Unmeasured(error=str(error))


def _raw(properties: Properties | Unmeasured) -> Video | Unmeasured:
    """A raw MKV's measurements: its properties alone, which pairing reads. Its
    video stream's length isn't read by any rule, so not being able to read
    it doesn't fail it."""
    return properties if isinstance(properties, Unmeasured) else Video.of(properties)
