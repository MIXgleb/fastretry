"""
Check the documentation and layout conventions of the project.

Run it from the repository root::

    python scripts/check_docstrings.py

Every violation is printed as ``path:line: [CODE] message``; the command exits
with ``0`` when all rules hold and with ``1`` otherwise.
"""

import ast
import pathlib
import sys
from typing import (
    TYPE_CHECKING,
)

from scripts._rules import (
    RULES,
    SourceFile,
)

if TYPE_CHECKING:
    from typing import (
        Final,
    )


_SCAN_TARGETS: "Final[tuple[str, ...]]" = (
    "fastretry",
    "scripts",
    "benchmarks",
    "tests",
    "docs/source",
)
"""Files and directories scanned for violations."""

_SKIPPED_PARTS: "Final[frozenset[str]]" = frozenset({
    "__pycache__",
})
"""Path parts that never contain sources."""


def _collect_files() -> list[pathlib.Path]:
    """
    Collect every Python file of the scanned targets, sorted.

    Returns
    -------
    list[Path]
        Files to check, without the skipped directories.

    """
    files: list[pathlib.Path] = []

    for target in _SCAN_TARGETS:
        path = pathlib.Path(target)

        if path.is_dir():
            files.extend(sorted(path.rglob("*.py")))
        elif path.is_file():
            files.append(path)
    return [file for file in files if not _SKIPPED_PARTS & set(file.parts)]


def _read_sources() -> list[SourceFile]:
    """
    Read and parse every scanned file.

    Returns
    -------
    list[SourceFile]
        Parsed files, ready to be checked.

    """
    files: list[SourceFile] = []

    for path in _collect_files():
        source = path.read_text(encoding="utf-8")
        files.append(
            SourceFile(
                path=path,
                lines=tuple(source.splitlines()),
                tree=ast.parse(source, filename=str(path)),
            )
        )
    return files


def main() -> int:
    """
    Check every file, report the violations and return the exit code.

    Returns
    -------
    int
        ``0`` when all rules hold, ``1`` when at least one violation was found.

    """
    files = _read_sources()
    rules = [rule() for rule in RULES]

    for rule in rules:
        rule.prepare(files)

    problems = [problem for rule in rules for file in files for problem in rule.check(file)]

    for problem in problems:
        print(problem)

    print(f"--- {len(files)} files, {len(problems)} violations ---")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
