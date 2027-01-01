"""Only the executor changes anything under the video root (*Rules that protect
the library*, in `AGENTS.md`).

Two halves. The static one reads every module in `src/reelbarrow` for the
calls that write, rename or remove, and allows them only where the write is
known to land outside the video root, or is the executor's own. The runtime
one (`share_guard`, used by every test that builds a share) catches what
reading can't see, such as a library writing on a module's behalf.

Neither sees a tool's own writes, which are its process's, so both judge a
tool by its command. Only the executor runs one that writes, such as
mkvpropedit. Only it and `analysis/tools.py` start a process at all, and every
command the analysis gives `tools.py` is written out where it is given,
naming one of `share_guard.READING_TOOLS`, with words that
`share_guard.writing` finds write no file.
"""

import ast
import json
from pathlib import Path

import pytest
import share_guard

from reelbarrow import manifest
from reelbarrow.analysis import tools, video
from reelbarrow.analysis.probe import probe
from reelbarrow.executor import Writer

SOURCE = share_guard.SOURCE

# Modules whose writes are theirs to make, and where they land.
WRITERS = {
    # The share's one choke point, which dry run stops.
    "executor.py": "under the video root",
    # The manifest exporter: a separate process that never mounts the library
    # and writes only in its own --out (docs/exporter.md).
    "exporter.py": "its --out",
    # The case folder: reelbarrow's own account of each plan, written in dry
    # run too, wherever REELBARROW_CASE_DIR is set (Will, 2026-12-14), and
    # never the library.
    "case_folder.py": "REELBARROW_CASE_DIR",
    # `reelbarrow replay --export`: one case as a fixture, in a folder it
    # refuses inside the video root (`test_replay.py` holds that).
    "replay.py": "--export's folder, outside the video root",
    # A file replaced whole, for the two above, in their folders: the runtime
    # guard judges its writes as its caller's, and only they import it.
    "atomic.py": "its caller's folder",
}
# Who may use atomic.py's writes.
ATOMIC_CALLERS = frozenset({"exporter.py", "case_folder.py"})
# Single calls elsewhere, each landing outside the video root.
EXCEPTIONS = {
    # The schema files in docs/, by a developer's `python -m`.
    ("manifest.py", "write_text"),
    ("disc_record.py", "write_text"),
    ("case.py", "write_text"),
    # A pipeline's stderr, in the system's temporary directory.
    ("analysis/tools.py", "tempfile.TemporaryFile"),
}

# Methods that change a file whatever object they're called on; none is a
# name any other type in the standard library uses for something else.
CHANGING_METHODS = frozenset(
    {
        "write_text",
        "write_bytes",
        "touch",
        "mkdir",
        "makedirs",
        "rmdir",
        "removedirs",
        "unlink",
        "rename",
        "renames",
        "symlink_to",
        "hardlink_to",
        "chmod",
        "lchmod",
        "chown",
        "lchown",
        "utime",
        "rmtree",
        "mkfifo",
        "mknod",
    }
)
# Functions of these modules that change files; for shutil and tempfile, all
# but those listed as reading.
CHANGING_FUNCTIONS = {
    "os": frozenset(
        {
            "open",
            "fdopen",
            "write",
            "remove",
            "replace",
            "link",
            "symlink",
            "truncate",
            "ftruncate",
            "chflags",
            "setxattr",
            "removexattr",
        }
    )
    | CHANGING_METHODS,
    "sqlite3": frozenset({"connect"}),
}
READING = {
    "shutil": frozenset({"which", "disk_usage", "get_terminal_size"}),
    "tempfile": frozenset({"gettempdir"}),
}
WRITING_MODES = frozenset("wax+")


def _dotted(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted(node.value)
        return f"{base}.{node.attr}" if base else None
    return None


def _changes(module: str, name: str) -> bool:
    if module in READING:
        return name not in READING[module]
    return name in CHANGING_FUNCTIONS.get(module, ())


def _mode_writes(call: ast.Call, position: int) -> bool:
    mode = next((k.value for k in call.keywords if k.arg == "mode"), None)
    if mode is None and len(call.args) > position:
        mode = call.args[position]
    if mode is None:
        return False
    if isinstance(mode, ast.Constant) and isinstance(mode.value, str):
        return bool(WRITING_MODES & set(mode.value))
    # A mode not written out can't be read here, so it counts.
    return True


def writes(source: str) -> list[str]:
    """Each call in a module's source that changes a file: its name."""
    found = []
    imported: dict[str, str] = {}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module in (
            *CHANGING_FUNCTIONS,
            *READING,
        ):
            for alias in node.names:
                if _changes(node.module, alias.name):
                    imported[alias.asname or alias.name] = f"{node.module}.{alias.name}"
        if not isinstance(node, ast.Call):
            continue
        name = _dotted(node.func)
        func = node.func
        if isinstance(func, ast.Name):
            if func.id in imported:
                found.append(imported[func.id])
            elif func.id == "open" and _mode_writes(node, 1):
                found.append("open")
            continue
        if not isinstance(func, ast.Attribute):
            continue
        base = _dotted(func.value)
        if base in CHANGING_FUNCTIONS or base in READING:
            if _changes(base, func.attr):
                found.append(f"{base}.{func.attr}")
        elif func.attr in CHANGING_METHODS:
            found.append(func.attr)
        elif func.attr == "open" and _mode_writes(node, 1 if base == "io" else 0):
            found.append(name or "open")
    return found


# Functions that start a process.
STARTING = {
    "subprocess": frozenset(
        {
            "run",
            "Popen",
            "call",
            "check_call",
            "check_output",
            "getoutput",
            "getstatusoutput",
        }
    ),
    "os": frozenset(
        {
            "system",
            "popen",
            "posix_spawn",
            "posix_spawnp",
            *(f"exec{s}" for s in ("l", "le", "lp", "lpe", "v", "ve", "vp", "vpe")),
            *(f"spawn{s}" for s in ("l", "le", "lp", "lpe", "v", "ve", "vp", "vpe")),
        }
    ),
    "asyncio": frozenset({"create_subprocess_exec", "create_subprocess_shell"}),
    "pty": frozenset({"spawn"}),
}
# The analysis's own, each with how many commands it takes, before anything
# else it is given.
TOOLS = "reelbarrow.analysis.tools"
WRAPPERS = {f"{TOOLS}.run": 1, f"{TOOLS}.pipe": 2, f"{TOOLS}.feed": 1}
# Modules that start a process themselves: the executor runs what it needs,
# and tools.py what the analysis gives it.
STARTERS = frozenset({"executor.py", "analysis/tools.py"})


def _word(node: ast.expr) -> str | None:
    """A command's word as the source spells it, or None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _program(node: ast.expr) -> str:
    """The tool a command written out names, or `?`."""
    if not isinstance(node, ast.List | ast.Tuple) or not node.elts:
        return "?"
    program, *args = [_word(element) for element in node.elts]
    if program is None:
        return "?"
    if why := share_guard.writing(program, args):
        return f"{program}, {why}"
    return program


def processes(source: str) -> list[tuple[str, str]]:
    """Each call in a module's source that starts a process, or gives the
    analysis's `run`, `pipe`, or `feed` a command: the function, and the tool
    each command names."""
    tree = ast.parse(source)
    imported: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                imported[alias.asname or alias.name] = f"{node.module}.{alias.name}"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                imported[alias.asname or alias.name] = alias.name
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _dotted(node.func)
        if name is None:
            continue
        head, _, rest = name.partition(".")
        full = imported.get(head, head) + (f".{rest}" if rest else "")
        module, _, function = full.rpartition(".")
        if full in WRAPPERS:
            given = [*node.args, *(k.value for k in node.keywords)]
            commands = given[: WRAPPERS[full]]
            found += [(full, _program(command)) for command in commands]
        elif function in STARTING.get(module, ()):
            command = next(
                iter(
                    [*node.args, *(k.value for k in node.keywords if k.arg == "args")]
                ),
                None,
            )
            found.append((full, "?" if command is None else _program(command)))
    return found


def modules() -> list[Path]:
    return sorted(SOURCE.rglob("*.py"))


def test_only_the_executor_and_the_named_writers_change_files():
    found = [
        f"{module}: {call}"
        for path in modules()
        if (module := path.relative_to(SOURCE).as_posix()) not in WRITERS
        for call in writes(path.read_text())
        if (module, call) not in EXCEPTIONS
    ]
    assert found == []


def test_only_the_executor_runs_a_tool_that_writes():
    found = []
    for path in modules():
        module = path.relative_to(SOURCE).as_posix()
        if module == "executor.py":
            continue
        for call, program in processes(path.read_text()):
            if call in WRAPPERS:
                if program not in share_guard.READING_TOOLS:
                    found.append(f"{module}: {call} runs {program}")
            elif module not in STARTERS:
                found.append(f"{module}: {call}")
    assert found == []


def test_the_analysis_runs_tools_through_tools_py_and_the_executor_tags():
    """The rule above holds over something: each half of it is in use."""
    run = {
        program
        for path in modules()
        for call, program in processes(path.read_text())
        if call in WRAPPERS
    }
    assert run == {"ffprobe", "ffmpeg", "fpcalc", "lsdvd", "mkvmerge"}
    executor = (SOURCE / "executor.py").read_text()
    assert ("subprocess.run", "mkvpropedit") in processes(executor)


@pytest.mark.parametrize(
    ("source", "found"),
    [
        ("subprocess.run(['mkvpropedit', p])", [("subprocess.run", "mkvpropedit")]),
        ("import subprocess as sp\nsp.Popen(command)", [("subprocess.Popen", "?")]),
        (
            "from subprocess import check_output\ncheck_output(c)",
            [("subprocess.check_output", "?")],
        ),
        ("os.system('mkvpropedit f')", [("os.system", "?")]),
        ("os.execvp('sh', ['sh'])", [("os.execvp", "?")]),
        (
            f"from {TOOLS} import run\nrun(['mkvpropedit', p])",
            [(f"{TOOLS}.run", "mkvpropedit")],
        ),
        (
            "from reelbarrow.analysis import tools\ntools.run(['lsdvd', p])",
            [(f"{TOOLS}.run", "lsdvd")],
        ),
        (
            f"from {TOOLS} import pipe\npipe(['ffmpeg', '-i', p, '-'], ['fpcalc', '-'])",
            [(f"{TOOLS}.pipe", "ffmpeg"), (f"{TOOLS}.pipe", "fpcalc")],
        ),
        # What it feeds the tool is no command.
        (
            f"from {TOOLS} import feed\nfeed(['ffmpeg', '-i', '-', 'x.mkv'], chunks)",
            [(f"{TOOLS}.feed", "ffmpeg, to an output other than its stdout")],
        ),
        (
            f"from {TOOLS} import run\nrun(['ffmpeg', '-i', p, 'out.mkv'])",
            [(f"{TOOLS}.run", "ffmpeg, to an output other than its stdout")],
        ),
        # A file written beside the stdout, by an output or an option.
        (
            (
                f"from {TOOLS} import run\n"
                "run(['ffmpeg', '-i', p, 'x.mkv', '-f', 'streamhash', '-'])"
            ),
            [(f"{TOOLS}.run", "ffmpeg, with x.mkv")],
        ),
        (
            f"from {TOOLS} import run\nrun(['ffmpeg', '-report', '-i', p, '-'])",
            [(f"{TOOLS}.run", "ffmpeg, with -report")],
        ),
        (
            f"from {TOOLS} import run\nrun(['ffmpeg', '-i', p, '-f', 'hls', '-'])",
            [(f"{TOOLS}.run", "ffmpeg, with -f hls")],
        ),
        (
            f"from {TOOLS} import run\nrun(['ffmpeg', '-i', p, '-f', f, '-'])",
            [(f"{TOOLS}.run", "ffmpeg, with -f unknown")],
        ),
        (
            f"from {TOOLS} import run\nrun(['ffmpeg', '-i', p, *more, '-'])",
            [(f"{TOOLS}.run", "ffmpeg, with a word not written out")],
        ),
        (
            f"from {TOOLS} import run\nrun(['mkvmerge', '-J', p])",
            [(f"{TOOLS}.run", "mkvmerge")],
        ),
        (
            f"from {TOOLS} import run\nrun(['mkvmerge', '-o', out, p])",
            [(f"{TOOLS}.run", "mkvmerge, other than to identify a file")],
        ),
        (f"from {TOOLS} import run\nrun(command)", [(f"{TOOLS}.run", "?")]),
        # Not a process: a name that only looks like one.
        ("results.run(x)\nsystem(c)", []),
    ],
)
def test_the_scan_finds_each_process_started(source, found):
    assert processes(source) == found


def test_only_the_named_writers_use_atomic_writes():
    importers = set()
    for path in modules():
        module = path.relative_to(SOURCE).as_posix()
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                named = [f"{node.module}.{alias.name}" for alias in node.names]
                named.append(node.module or "")
            elif isinstance(node, ast.Import):
                named = [alias.name for alias in node.names]
            else:
                continue
            if "reelbarrow.atomic" in named:
                importers.add(module)
    assert importers == ATOMIC_CALLERS


def test_every_exception_is_still_needed():
    found = {
        (path.relative_to(SOURCE).as_posix(), call)
        for path in modules()
        for call in writes(path.read_text())
    }
    # Empty, or the exceptions no call needs any more.
    assert EXCEPTIONS - found == set()
    assert all((SOURCE / module).exists() for module in WRITERS)


@pytest.mark.parametrize(
    ("source", "call"),
    [
        ("open(p, 'w')", "open"),
        ("open(p, mode='ab')", "open"),
        ("open(p, m)", "open"),
        ("path.open('r+')", "path.open"),
        ("path.write_bytes(b'')", "write_bytes"),
        ("self.root.joinpath(n).mkdir()", "mkdir"),
        ("p.rename(q)", "rename"),
        ("os.replace(p, q)", "os.replace"),
        ("os.open(p, os.O_RDONLY)", "os.open"),
        ("shutil.move(p, q)", "shutil.move"),
        ("shutil.copy2(p, q)", "shutil.copy2"),
        ("from os import remove\nremove(p)", "os.remove"),
        ("from shutil import rmtree as gone\ngone(p)", "shutil.rmtree"),
        ("sqlite3.connect(p)", "sqlite3.connect"),
        ("tempfile.NamedTemporaryFile(dir=p)", "tempfile.NamedTemporaryFile"),
    ],
)
def test_the_scan_finds_a_module_that_writes(source, call):
    assert writes(source) == [call]


@pytest.mark.parametrize(
    "source",
    [
        "open(p)",
        "open(p, 'rb')",
        "path.open()",
        "text.replace('a', 'b')",
        "names.remove(x)",
        "shutil.which('ffprobe')",
        "os.stat(p)",
    ],
)
def test_the_scan_passes_what_only_reads(source):
    assert writes(source) == []


# The runtime half, exercised: a module made to write under a guarded root is
# caught, and the executor and the exporter, in its own folder, are not.


def test_a_module_writing_under_the_root_is_caught(tmp_path, monkeypatch):
    root = tmp_path / "video"
    root.mkdir()
    monkeypatch.setattr(manifest, "SCHEMA_FILE", root / "movies.json")
    made = share_guard.guard(root)
    try:
        manifest.write_schema()
    finally:
        violations = share_guard.release(made)
    assert violations
    assert all(v.startswith("manifest.py: ") for v in violations)


def test_the_same_write_outside_the_root_is_not(tmp_path, monkeypatch):
    root = tmp_path / "video"
    root.mkdir()
    monkeypatch.setattr(manifest, "SCHEMA_FILE", tmp_path / "schema.json")
    made = share_guard.guard(root)
    try:
        manifest.write_schema()
    finally:
        assert share_guard.release(made) == []


def test_a_module_made_to_run_mkvpropedit_is_caught(tmp_path, ffmpeg):
    root = tmp_path / "video"
    root.mkdir()
    film = ffmpeg("video/film.mkv", "-f", "lavfi", "-i", "testsrc=d=1")
    made = share_guard.guard(root)
    try:
        tools.run(["mkvpropedit", str(film), "--edit", "info", "--set", "title=x"])
    finally:
        violations = share_guard.release(made)
    assert violations == ["tools.py: ran mkvpropedit"]


def test_a_module_made_to_run_ffmpeg_to_a_file_is_caught(tmp_path, ffmpeg):
    root = tmp_path / "video"
    root.mkdir()
    film = ffmpeg("video/film.mkv", "-f", "lavfi", "-i", "testsrc=d=1")
    made = share_guard.guard(root)
    try:
        tools.run(["ffmpeg", "-v", "error", "-i", str(film), str(root / "x.mkv")])
    finally:
        violations = share_guard.release(made)
    assert violations == ["tools.py: ran ffmpeg, to an output other than its stdout"]


def test_a_module_running_a_tool_that_reads_is_not(tmp_path, ffmpeg):
    root = tmp_path / "video"
    root.mkdir()
    film = ffmpeg("video/film.mkv", "-f", "lavfi", "-i", "testsrc=d=1")
    made = share_guard.guard(root)
    try:
        probe(film)
        video.stream_packets(film)
    finally:
        assert share_guard.release(made) == []


def test_the_executor_writes_under_the_root(tmp_path, guarded):
    root = tmp_path / "video"
    root.mkdir()
    guarded(root)
    writer = Writer(root, dry_run=False)
    writer.make_folder("movies")
    writer.write("movies/movie.nfo", b"<movie/>")
    assert (root / "movies" / "movie.nfo").read_bytes() == b"<movie/>"


def test_the_case_folder_is_written_wherever_it_is_set_and_nowhere_else(tmp_path):
    """Under the video root too; a case aimed outside it, by a name that
    leaves the folder, is caught."""
    from reelbarrow import case_folder

    root = tmp_path / "video"
    cases = root / "cases"
    cases.mkdir(parents=True)
    made = share_guard.guard(root)
    made.allow("case_folder.py", cases)
    try:
        case_folder._write(cases / "arm-1" / "reelbarrow-a.json", b"{}")
        case_folder._write(root / "movies" / "reelbarrow-a.json", b"{}")
    finally:
        violations = share_guard.release(made)
    assert (cases / "arm-1" / "reelbarrow-a.json").read_bytes() == b"{}"
    assert violations
    assert all(str(cases) not in v for v in violations)


def test_the_exporter_writes_in_its_own_folder_and_nowhere_else(tmp_path):
    """Through `atomic.py`, whose writes are judged as the exporter's."""
    from zoneinfo import ZoneInfo

    from reelbarrow.exporter import ArmPaths, Exporter

    root = tmp_path / "video"
    out = root / "import" / "manifests"
    out.mkdir(parents=True)
    paths = ArmPaths.parse(["/root/video=import/automatic-ripping-machine"])
    zone = ZoneInfo("Etc/UTC")
    made = share_guard.guard(root)
    made.allow("exporter.py", out)
    try:
        for folder in (out, root):
            exporter = Exporter(
                db=tmp_path / "arm.db", out=folder, root=paths, zone=zone
            )
            exporter._write_if_changed("manifest-arm-1-1.json", json.dumps({}).encode())
    finally:
        violations = share_guard.release(made)
    assert violations
    assert all(str(out) not in v for v in violations)
