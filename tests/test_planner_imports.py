"""The planner and its stages import only types (*The planner's structure*,
in the design): never a client, a service interface or the executor, so
nothing the planner runs can reach the network or `Writer`, by construction.

Read from the source, as `test_write_guard.py` reads it, and followed through
every module of reelbarrow's the planner reaches, imports inside functions
included: a type module that imported a client would carry the client in.
"""

import ast
from pathlib import Path

import share_guard

SOURCE = share_guard.SOURCE

# The planner and its stages; the stages are reached through it.
PLANNER = ("reelbarrow.plan", "reelbarrow.extras")

# What none of them may reach.
REFUSED = {
    # Clients: each calls its service, or reads or writes the share.
    "reelbarrow.tmdb.client": "TMDB's client",
    "reelbarrow.thediscdb.client": "TheDiscDB's client",
    "reelbarrow.fanart": "fanart.tv's client",
    "reelbarrow.plex": "Plex's client",
    "reelbarrow.sidecars": "fetches artwork",
    "reelbarrow.library": "the library on the share",
    # Measuring the share, the gatherer's: the planner reads its document.
    "reelbarrow.analyse.measure": "measures the share",
    "reelbarrow.analysis": "the analysis tools",
    # The service interfaces: the gatherer asks, and the planner reads answers.
    "reelbarrow.interfaces": "the service interfaces",
    # What writes, and what runs it.
    "reelbarrow.executor": "the executor",
    "reelbarrow.cli": "the command line",
    "reelbarrow.web": "the web UI",
    "reelbarrow.exporter": "the exporter",
    "httpx": "an HTTP client",
}

# Imports the planner makes today that the design moves to the gatherer,
# each by the name it imports: (importer, module) to names. Each goes when
# the gatherer asks the question before planning; the test below fails on
# one no longer used, so the list only shrinks.
ALLOWED = {
    # TMDB is asked while identifying, and the library while laying out (its
    # targets' states, and which folders hold the film), until those
    # questions are needs the gatherer meets. One entry
    # for each module that imports an interface, since each import is
    # checked where it is made: the two stages that ask, and `plan`, which
    # only names both in its signature to pass them on.
    ("reelbarrow.plan", "reelbarrow.interfaces"): frozenset({"Tmdb", "Library"}),
    ("reelbarrow.stages.identify", "reelbarrow.interfaces"): frozenset({"Tmdb"}),
    ("reelbarrow.stages.lay_out", "reelbarrow.interfaces"): frozenset({"Library"}),
}


def _path(module: str) -> Path | None:
    """The source file of one of reelbarrow's modules, if it is one."""
    parts = module.split(".")
    if parts[0] != "reelbarrow":
        return None
    base = SOURCE.joinpath(*parts[1:])
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _imports(module: str) -> list[tuple[str, frozenset[str]]]:
    """Each module one module imports, with the names it takes from it; a
    whole module imported takes no names."""
    path = _path(module)
    assert path is not None
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    found: list[tuple[str, frozenset[str]]] = []
    for node in ast.walk(ast.parse(path.read_text(), str(path))):
        if isinstance(node, ast.Import):
            found += [(alias.name, frozenset()) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                anchor = package.rsplit(".", node.level - 1)[0]
                base = f"{anchor}.{base}" if base else anchor
            names = []
            for alias in node.names:
                # `from reelbarrow import names` imports a module, not a name.
                if _path(f"{base}.{alias.name}") is not None:
                    found.append((f"{base}.{alias.name}", frozenset()))
                else:
                    names.append(alias.name)
            if names:
                found.append((base, frozenset(names)))
    return found


def _refused(module: str) -> str | None:
    for refused, what in REFUSED.items():
        if module == refused or module.startswith(f"{refused}."):
            return what
    return None


def _reached() -> tuple[list[str], set[tuple[str, str]]]:
    """Every refused import the planner reaches, as the chain that reaches
    it, and the allowed imports it made."""
    problems: list[str] = []
    used: set[tuple[str, str]] = set()
    chains = {module: [module] for module in PLANNER}
    queue = list(PLANNER)
    while queue:
        module = queue.pop(0)
        for imported, names in _imports(module):
            chain = [*chains[module], imported]
            what = _refused(imported)
            if what is not None:
                allowed = ALLOWED.get((module, imported))
                if allowed is not None and names and names <= allowed:
                    used.add((module, imported))
                    continue
                taken = f" ({', '.join(sorted(names))})" if names else ""
                problems.append(f"{' -> '.join(chain)}{taken}: {what}")
                continue
            # A package's own `__init__` is reached by importing under it.
            reached = [imported]
            while "." in reached[-1]:
                reached.append(reached[-1].rpartition(".")[0])
            for one in reached:
                if _path(one) is not None and one not in chains:
                    chains[one] = [*chains[module], one]
                    queue.append(one)
    return problems, used


def test_the_planner_reaches_no_client_interface_or_executor():
    problems, _ = _reached()
    assert not problems, "\n".join(problems)


def test_every_allowed_import_is_still_made():
    _, used = _reached()
    assert set(ALLOWED) == used, f"no longer imported: {set(ALLOWED) - used}"


def test_the_types_reach_nothing_of_reelbarrows_but_types():
    """`model` imports nothing of reelbarrow's, and each source's types
    nothing of reelbarrow's but `model`, so importing a type never brings a
    client with it."""
    assert not [
        m for m, _ in _imports("reelbarrow.model") if m.startswith("reelbarrow")
    ]
    for source in ("reelbarrow.tmdb", "reelbarrow.thediscdb"):
        mine = [m for m, _ in _imports(source) if m.startswith("reelbarrow")]
        assert set(mine) <= {"reelbarrow.model"}, (source, mine)


def test_the_guard_sees_an_import_inside_a_function(tmp_path, monkeypatch):
    """A deferred import counts: one in a function body is read like one at
    the top."""
    package = tmp_path / "reelbarrow"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "plan.py").write_text(
        "def ask():\n    from reelbarrow.tmdb.client import Client\n"
    )
    (package / "extras.py").write_text("")
    monkeypatch.setattr(f"{__name__}.SOURCE", package)
    monkeypatch.setattr(f"{__name__}.ALLOWED", {})
    problems, _ = _reached()
    assert problems == [
        "reelbarrow.plan -> reelbarrow.tmdb.client (Client): TMDB's client"
    ]
