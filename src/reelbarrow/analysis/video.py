from pathlib import Path

from reelbarrow.analysis.tools import AnalysisError, run


def md5(path: Path) -> str:
    """MD5 of the video stream's packets, with no decoding.

    Equal hashes mean interchangeable files: the encoder ARM runs is
    deterministic for identical input, and the hash ignores the container,
    audio, and subtitles. `0:V` rather than `0:v` leaves out cover art, which
    ffmpeg presents as a video stream.
    """
    output = run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:V",
            "-c",
            "copy",
            "-f",
            "md5",
            "-",
        ]
    ).decode()
    key, _, digest = output.strip().partition("=")
    if key != "MD5" or len(digest) != 32:
        raise AnalysisError(f"ffmpeg md5 output not understood: {output!r}")
    return digest


def streams_md5(path: Path) -> str:
    """MD5 of every video, audio, and subtitle stream's packets, in the
    file's order, with no decoding: equal in two files, the same picture,
    sound, and subtitles, whatever their containers' tags.

    A file's video alone (`md5`) can match where its audio doesn't: one
    preset changing only the audio gives the same video, so the video's
    hash can't say two copies are interchangeable. reelbarrow's edit
    writes tags and flags, never packets, so a filed copy hashes as it did
    before filing (job 145's, *Von Ryan's Express*, against job 153's
    re-rip). `?` takes a stream kind the file may have none of; `0:V`
    leaves out cover art, as `md5` does."""
    output = run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:V",
            "-map",
            "0:a?",
            "-map",
            "0:s?",
            "-c",
            "copy",
            "-f",
            "md5",
            "-",
        ]
    ).decode()
    key, _, digest = output.strip().partition("=")
    if key != "MD5" or len(digest) != 32:
        raise AnalysisError(f"ffmpeg md5 output not understood: {output!r}")
    return digest
