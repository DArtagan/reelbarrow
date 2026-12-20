"""`MEASURE_VERSION` is raised by any change to how the share is measured.

An earlier case's measurement is reused only where its `measure_version`
is today's, so a change to measuring that forgot to raise it would reuse
stale measurements silently. This test hashes the measuring code and
compares it with `MEASURING_SHA256`, recorded beside the version. A change
fails it until one of two deliberate acts, each in the diff:

- the change measures differently: raise `MEASURE_VERSION`, and record the
  new hash;
- it doesn't (a comment, a rename): record the new hash alone.
"""

import hashlib
import re
from pathlib import Path

from reelbarrow import analyse

SOURCE = Path(analyse.__file__).parents[1]
# The measuring: what it records, and how. The line recording the hash is
# left out of its own hash.
MEASURING = ("analyse/__init__.py", "analyse/measure.py", "analysis/*.py")
RECORDED = re.compile(r'^MEASURING_SHA256 = "[0-9a-f]{64}"\n', re.MULTILINE)


def measuring_sha256() -> str:
    digest = hashlib.sha256()
    files = sorted({p for pattern in MEASURING for p in SOURCE.glob(pattern)})
    for path in files:
        text = RECORDED.sub("", path.read_text())
        digest.update(str(path.relative_to(SOURCE)).encode() + b"\0")
        digest.update(text.encode() + b"\0")
    return digest.hexdigest()


def test_the_measuring_is_as_its_version_records():
    found = measuring_sha256()
    assert found == analyse.MEASURING_SHA256, (
        "The measuring code changed. If it measures differently, raise "
        "MEASURE_VERSION in reelbarrow/analyse/__init__.py; either way, set "
        f'MEASURING_SHA256 = "{found}" there.'
    )


def test_the_hash_leaves_out_its_own_line():
    text = (SOURCE / "analyse/__init__.py").read_text()
    assert len(RECORDED.findall(text)) == 1
