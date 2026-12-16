"""Which reelbarrow is running: `version()`, what a case, the exporter's
liveness, and replay record of the code that made them.

The installed package's version alone names the release it was built
from, which is right for the image, built from its tag. Anything else -
a checkout, or a branch's zipapp run in the pod - runs code that release
doesn't hold, though its package still says that release until the next
release's pull request bumps it. So the version is the release with the
commit as a PEP 440 local label, `0.10.1+gfee1b67`: it says the code
came after 0.10.1, and sorts after it, without guessing the next
release's number, which release-please decides only when it is made.

The commit is the checkout's, read from `.git` without running git, or,
in a zipapp, the `COMMIT` file its recipe writes beside this module
(`docs/usage.md`). The image has neither, so it is its release. A
checkout's commit is its `HEAD`: changes not yet committed aren't seen.
"""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as installed
from importlib.resources import files
from pathlib import Path

# In a zipapp, beside this module: the commit it was built from, as the
# recipe in `docs/usage.md` writes it.
COMMIT_FILE = "COMMIT"


def release() -> str:
    """The installed package's version, or `unknown`."""
    try:
        return installed("reelbarrow")
    except PackageNotFoundError:
        return "unknown"


def commit() -> str | None:
    """The short commit of the code running, where it isn't a release:
    its checkout's, or a zipapp's `COMMIT`. None for a release."""
    checkout = checkout_commit(Path(__file__).resolve().parents[2])
    if checkout is not None:
        return checkout
    try:
        written = (files("reelbarrow") / COMMIT_FILE).read_text().strip()
    except (FileNotFoundError, NotADirectoryError):
        return None
    return written or None


def labelled(release: str, commit: str | None) -> str:
    """`release`, with `commit` as its local label where there is one."""
    return release if commit is None else f"{release}+g{commit}"


def version() -> str:
    """The version of the code running: its release, or its release and
    commit (`labelled`)."""
    return labelled(release(), commit())


def checkout_commit(root: Path) -> str | None:
    """The short commit checked out at `root`, or None if `root` isn't a
    checkout.

    It reads `.git` directly, without running git. It follows a
    worktree's `.git` file, a branch's ref, and `packed-refs`.
    """
    dot_git = root / ".git"
    try:
        if dot_git.is_file():
            pointer = dot_git.read_text().strip()
            git_dir = (root / pointer.removeprefix("gitdir:").strip()).resolve()
        else:
            git_dir = dot_git
        head = (git_dir / "HEAD").read_text().strip()
        if not head.startswith("ref:"):
            return head[:7]
        ref = head.removeprefix("ref:").strip()
        common = git_dir
        if (git_dir / "commondir").is_file():
            common = (git_dir / (git_dir / "commondir").read_text().strip()).resolve()
        for folder in (git_dir, common):
            if (folder / ref).is_file():
                return (folder / ref).read_text().strip()[:7]
        packed = common / "packed-refs"
        if packed.is_file():
            for line in packed.read_text().splitlines():
                sha, _, name = line.partition(" ")
                if name == ref:
                    return sha[:7]
    except OSError:
        return None
    return None
