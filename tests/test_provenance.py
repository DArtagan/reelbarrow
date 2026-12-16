"""Which reelbarrow is running, as a case records it: a release, or a
release and the commit after it."""

import subprocess
import sys
import zipfile
from pathlib import Path

from reelbarrow import provenance

SRC = Path(provenance.__file__).parent


def test_the_commit_is_read_from_a_checkout_without_git(tmp_path):
    git = tmp_path / ".git"
    (git / "refs" / "heads").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    (git / "refs" / "heads" / "main").write_text("4f1c2abdeadbeef\n")
    assert provenance.checkout_commit(tmp_path) == "4f1c2ab"
    (git / "refs" / "heads" / "main").unlink()
    (git / "packed-refs").write_text("# pack\n0123456789ab refs/heads/main\n")
    assert provenance.checkout_commit(tmp_path) == "0123456"
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    (git / "worktrees" / "w").mkdir(parents=True)
    (git / "worktrees" / "w" / "HEAD").write_text("ref: refs/heads/main\n")
    (git / "worktrees" / "w" / "commondir").write_text("../..\n")
    (worktree / ".git").write_text(f"gitdir: {git / 'worktrees' / 'w'}\n")
    assert provenance.checkout_commit(worktree) == "0123456"
    assert provenance.checkout_commit(tmp_path / "nowhere") is None


def test_a_release_is_its_version_and_code_after_one_carries_its_commit():
    """A PEP 440 local label, so it says which code, keeps the release
    it follows as its public version, and never guesses the next
    release's number."""
    assert provenance.labelled("0.10.1", None) == "0.10.1"
    after = provenance.labelled("0.10.1", "fee1b67")
    assert after == "0.10.1+gfee1b67"
    assert after.partition("+")[0] == "0.10.1"


def test_a_checkout_plans_as_its_commit(monkeypatch):
    """The tests run from a checkout, so a case made here names it."""
    monkeypatch.setattr(provenance, "release", lambda: "0.10.1")
    monkeypatch.setattr(provenance, "checkout_commit", lambda root: "fee1b67")
    assert provenance.version() == "0.10.1+gfee1b67"


def test_a_zipapp_names_the_commit_its_recipe_wrote(tmp_path):
    """No `.git` in a zipapp: the recipe in `docs/usage.md` writes
    `COMMIT` beside the module, and the version reads it."""
    archive = tmp_path / "rb.pyz"
    with zipfile.ZipFile(archive, "w") as pyz:
        for path in SRC.rglob("*.py"):
            pyz.write(path, Path("reelbarrow") / path.relative_to(SRC))
        pyz.writestr("reelbarrow/COMMIT", "fee1b67\n")
        pyz.writestr(
            "__main__.py",
            "from reelbarrow import provenance\nprint(provenance.commit())\n",
        )
    ran = subprocess.run(
        [sys.executable, "-I", str(archive)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert ran.stdout.strip() == "fee1b67"


def test_a_release_has_no_commit(tmp_path):
    """An installed package, as the image's: no checkout above it and no
    `COMMIT` in it, so its version is its release."""
    package = tmp_path / "site" / "reelbarrow"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "provenance.py").write_text((SRC / "provenance.py").read_text())
    script = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "from reelbarrow import provenance; print(provenance.commit())"
    )
    ran = subprocess.run(
        [sys.executable, "-I", "-c", script, str(tmp_path / "site")],
        capture_output=True,
        text=True,
        check=True,
    )
    assert ran.stdout.strip() == "None"
