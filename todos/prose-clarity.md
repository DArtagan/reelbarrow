# prose-clarity: the design split from its evidence, and the prose brought to *How it is phrased*

## Opening prompt

> Split `docs/design.md` into the design and its evidence, then rewrite the
> repository's prose to the rules in `AGENTS.md`'s *How it is phrased*.
> Read `todos/prose-clarity.md`. Move and reword only, never change what a
> sentence says; a fact that reads wrong once untangled goes to Will, not
> into the rewrite.

## Why

Pull request 49 added four rules to *How it is phrased* (Will, 2026-12-11):
the serial comma, one job per comma, a list ending its clause, and sentences
with a subject and a verb. The serial comma made an older habit show. The
prose strings facts together as asides ("X, the Y, Z's W") where it could
write sentences with verbs, and a comma doing two jobs leaves the reader to
guess which one each comma does. Will's example, from `docs/exporter.md`:

> **Never partial, never missing**, in about 3,000 reads by a lone reader
> opening, reading, and closing every 1.5 to 2 seconds, which saw every
> rewrite.

The list runs on into an aside about the reader, two lines back. Rewritten:

> **Never partial, never missing.** A lone reader read the file about 3,000
> times, opening and closing it every 1.5 to 2 seconds. It saw every rewrite
> and never a partial or missing file.

Pull request 49 rewrote the prose it touched. This spec is the rest.

`docs/design.md` is also three kinds of writing in one file, about 2,450
lines on 2026-12-14, and only one of them is the design:

- **the design**: each rule, its threshold, the layout, and why, in a
  sentence or two;
- **the evidence**: the experiments log (E1–E62), and the measurements,
  surveys, and corrections behind each rule, each true as of a date;
- **status**: the fixtures table, *What exists today*, and the history of
  the raw copy's record.

A rule is hard to find among the paragraphs that justify it, and the
evidence only grows. `docs/architecture.md` already took what is built
out of it (manifest-loop, 2026-12-14). The deployment repository keeps
the same split as `disc-ripping.md` and `disc-ripping.evidence.md`.

The split comes first, so the rewrite is done once, on the smaller
document.

## The split

- **`docs/design.md`** keeps each rule, its threshold, and the reason a
  reader would otherwise undo it, citing the experiment it rests on as
  `(E38)`.
- **`docs/design.evidence.md`** takes the experiments table, and under a
  heading for each rule it supports, the measurements and narratives:
  *Disc identity*'s surveys, *Title identity*'s coverage tables,
  *Run-to-run variance*, *Correction: the Rescuers "duplicate"*,
  *Situation 9*'s investigation, the counts behind *Extras* and *Subtitle
  flags*. Its sections are named for the design's, so each rule's evidence
  is found by name.
- **`docs/fixtures.md`** takes *What is waiting*: the fixtures table and
  the backlog. It is acceptance status, compared against by each pod run.
- **Will's words leave `docs/`** (*How it is phrased*, in `AGENTS.md`). The
  design has about 46 quoted decisions. Each becomes the decision stated
  plainly, with its reason where a reader needs it. The date goes only
  where it says when something was true, which is evidence.
- **Links follow the moves.** Every reference to a moved section, in
  `docs/`, `todos/`, `AGENTS.md`, `README.md`, and the code's comments and
  docstrings, points at its new file. lychee checks the Markdown's.

Nothing is dropped in the split: each paragraph is moved, or merged with
the sentence that already says it. A sentence that the move leaves
meaning something else goes to Will.

Its own pull request, before the rewrite's.

## How much there is

Counted on 2026-12-11, once pull request 49's rewrite was done, over the
Markdown outside code blocks and the Python comments and docstrings. Table
rows were left out of the count, since a cell is often data:

| what | sentences |
|---|---|
| four commas or more | 184 |
| a list followed by another comma in its clause | 39 |

`docs/design.md` holds most of them: 70 and 15. The specs in `todos/` hold
about 45, most in `mutation-testing` and `library-conformance`. The tests hold about 25. Of the other files,
`docs/exporter.md` holds 11 and `src/reelbarrow/executor.py` 8.

A count finds candidates; it doesn't judge them. "Jobs 4, 15, 31, 38, and 41"
holds four commas and is fine. Each hit is read and judged by eye. The checker
that counted them is below; save it outside the tree, as AGENTS.md asks of
scripts, and run it from the checkout's root:

```bash
python3 -I check.py AGENTS.md README.md docs todos src tests
```

<details>
<summary><code>check.py</code></summary>

```python
"""Candidate sentences for *How it is phrased*, over Markdown outside code
blocks and Python comments and docstrings: those with four commas or more,
and those with a serial list ("A, B, and C") followed by another comma in its
clause. Table rows are skipped. Prints each as file:line, its kind and the
sentence, then the counts by file; each hit is for a person to judge.

    python3 -I check.py AGENTS.md README.md docs todos src tests
"""

import ast
import collections
import re
import sys
from pathlib import Path

LIST_THEN_COMMA = re.compile(r",[^,;:.()|]+, (and|or) [^,;:.()|]+,")
SENTENCE = re.compile(r"(?<=[.!?;])\s+(?=[A-Z*`(_\"])")


def markdown(lines):
    code, buf, first = False, [], 0
    for n, line in enumerate(lines, 1):
        if line.startswith("```"):
            code = not code
        starts = line.lstrip().startswith(("- ", "* ", "|", "#", "> ")) or re.match(
            r"\s*\d+\. ", line
        )
        if code or not line.strip() or starts:
            if buf:
                yield first, " ".join(buf)
            buf = []
            if code or not line.strip() or line.lstrip().startswith("|"):
                continue
        if not buf:
            first = n
        buf.append(line.strip())
    if buf:
        yield first, " ".join(buf)


def python(text, lines):
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Module | ast.FunctionDef | ast.ClassDef) and node.body:
            doc = node.body[0]
            if isinstance(doc, ast.Expr) and isinstance(doc.value, ast.Constant):
                if isinstance(doc.value.value, str):
                    yield doc.lineno, " ".join(doc.value.value.split())
    buf, first = [], 0
    for n, line in enumerate(lines, 1):
        if line.strip().startswith("#"):
            first = first if buf else n
            buf.append(line.strip().lstrip("# "))
        elif buf:
            yield first, " ".join(buf)
            buf = []


counts = collections.Counter()
for arg in sys.argv[1:]:
    root = Path(arg)
    for path in sorted(root.rglob("*")) if root.is_dir() else [root]:
        if path.suffix not in (".md", ".py") or "__pycache__" in path.parts:
            continue
        text = path.read_text()
        lines = text.splitlines()
        units = markdown(lines) if path.suffix == ".md" else python(text, lines)
        for line, unit in units:
            for sentence in SENTENCE.split(unit):
                kinds = []
                if sentence.count(",") >= 4:
                    kinds.append("commas")
                if LIST_THEN_COMMA.search(sentence):
                    kinds.append("list")
                for kind in kinds:
                    counts[str(path), kind] += 1
                if kinds:
                    print(f"{path}:{line} [{', '.join(kinds)}] {sentence}\n")

print("commas list  file")
for name in sorted({p for p, _ in counts}):
    print(f"{counts[name, 'commas']:6} {counts[name, 'list']:4}  {name}")
total = collections.Counter(kind for (_, kind), n in counts.items() for _ in range(n))
print(f"{total['commas']:6} {total['list']:4}  total")
```

</details>

## How

- **Wording only.** A rewrite keeps every fact, figure, and reference. A
  quote of Will's in `docs/` is replaced by the decision, as the split
  does; in a spec it is kept and never reworded. A sentence that turns out
  ambiguous once split, where either reading could be meant, is asked
  about, not decided.
- **The experiments table** (`docs/design.md`, the E rows) is a record. Its
  cells are rewritten into sentences where they read garbled, and their
  figures are left exactly as they are.
- **Specs about to be deleted** are skipped: a spec whose pull request is
  open rewrites its own prose.
- **Whether to check it in CI is decided at the end.** A hook on comma counts
  would block good text. Once the tree is clean, a check on the narrower
  pattern alone, a serial list followed by a comma in its clause, may be
  precise enough to hold. Measure its false hits on the clean tree before
  proposing it.

## Done when

- `docs/design.md` holds the design alone; its evidence is in
  `docs/design.evidence.md`, the fixtures table in `docs/fixtures.md`, and
  no quote of Will's is left in `docs/`. Every link to a moved section
  resolves.

- Every candidate the checker finds has been read, and rewritten or judged
  fine. It looks in `AGENTS.md`, `README.md`, `docs/`, `todos/`, `src/`, and
  `tests/`.
- `devenv test` passes, and every plan fixture is byte for byte unchanged,
  since a docstring is no rule.
- Whether to add a check to CI is decided, with its false hits on the clean
  tree measured, and Will's decision recorded here before the spec is
  deleted.
