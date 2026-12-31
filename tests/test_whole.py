"""Files hashed whole (`analysis.whole`), and a folder's measured by its need."""

import pytest

from reelbarrow.analyse import Hash, measure
from reelbarrow.analysis.tools import AnalysisError
from reelbarrow.analysis.whole import folder_hash
from reelbarrow.needs import FolderHash

FILES = {"STREAM/00000.m2ts": b"feature", "index.bdmv": b"titles"}


@pytest.fixture
def folder(tmp_path):
    def make(name: str, files: dict[str, bytes]):
        root = tmp_path / name
        for relative, data in files.items():
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_bytes(data)
        return root

    return make


def test_two_folders_of_the_same_files_hash_alike(folder):
    one, other = folder("one", FILES), folder("other", FILES)
    assert folder_hash(one, FILES) == folder_hash(other, reversed(list(FILES)))


@pytest.mark.parametrize(
    "files",
    [
        # One byte misread, the length right.
        {**FILES, "STREAM/00000.m2ts": b"feaTure"},
        {"STREAM/00001.m2ts": b"feature", "index.bdmv": b"titles"},
        {"STREAM/00000.m2ts": b"titles", "index.bdmv": b"feature"},
        {"index.bdmv": b"titles"},
    ],
)
def test_a_byte_a_name_or_a_file_differing_is_another_hash(folder, files):
    one, other = folder("one", FILES), folder("other", files)
    assert folder_hash(one, FILES) != folder_hash(other, files)


def test_a_file_that_cant_be_read_is_no_hash(folder):
    with pytest.raises(AnalysisError, match="couldn't be read whole"):
        folder_hash(folder("one", FILES), [*FILES, "gone"])


def test_a_folder_is_measured_by_its_every_file(folder, tmp_path):
    root = folder("raw", FILES)
    need = FolderHash.of(measure.folder(tmp_path, "raw"))
    assert measure.unchanged(tmp_path, need) is None
    assert measure.measure(tmp_path, need) == Hash(sha256=folder_hash(root, FILES))
    (root / "index.bdmv").write_bytes(b"others")
    assert measure.unchanged(tmp_path, need) == "raw changed"
