"""What a Matroska file says wrote it, and when.

ffprobe gives neither reliably: for a HandBrake transcode it names the
muxing library (`Lavf62.3.102`) and never the writing application, so
mkvmerge's identification is read (`-J`), which only reads the file.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from reelbarrow.analysis.tools import AnalysisError, run


@dataclass(frozen=True, slots=True)
class Written:
    # `HandBrake 1.11.2 2026070600`. None: the file doesn't say.
    application: str | None
    # In UTC, `2026-12-17T05:43:23Z`. None: the file doesn't say.
    date: str | None


def written(path: Path) -> Written:
    """The writing application and date of the Matroska file at `path`.
    Editing its tags and flags changes neither."""
    return parse(run(["mkvmerge", "-J", str(path)]))


def parse(output: bytes) -> Written:
    try:
        properties = json.loads(output)["container"]["properties"]
    except (ValueError, KeyError, TypeError) as error:
        raise AnalysisError(f"mkvmerge output not understood: {error}") from error
    return Written(
        application=properties.get("writing_application") or None,
        date=properties.get("date_utc"),
    )
