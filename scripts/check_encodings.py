"""
Check and normalize the encoding of every file tracked by Git.

A file of this repository must be UTF-8 without a byte order mark, and use
LF line endings unless ``.gitattributes`` asks for CRLF (Windows scripts).
Run the script to repair the working tree, or with ``--check`` to only
report what would change::

    uv run python scripts/check_encodings.py --check
    uv run python scripts/check_encodings.py

Files are taken from ``git ls-files``, so untracked and ignored files are
skipped. A file is treated as binary when it holds a NUL byte and does not
start with a UTF-16 byte order mark, the same heuristic Git uses; UTF-16 text
is converted to UTF-8 by the repairing run. Files that are not valid UTF-8 or
UTF-16 text are reported, but never rewritten, because their encoding cannot
be guessed.
"""

import argparse
import codecs
import os
import pathlib
import subprocess
import sys
from typing import (
    TYPE_CHECKING,
)

if TYPE_CHECKING:
    from typing import (
        Final,
    )


_GIT: "Final[str]" = "git"
"""Git executable, looked up on ``PATH``."""

_BOM_UTF8: "Final[bytes]" = codecs.BOM_UTF8
"""Byte order mark of UTF-8, which must not be present in a text file."""

_BOM_UTF16: "Final[tuple[bytes, ...]]" = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
"""Byte order marks of UTF-16, which is converted to UTF-8."""

_BINARY_MARKER: "Final[bytes]" = b"\x00"
"""Byte that marks a file as binary."""

_CRLF: "Final[str]" = "\r\n"
"""Windows line ending."""

_CR: "Final[str]" = "\r"
"""Line ending of classic Mac OS, which is normalized like the others."""

_LF: "Final[str]" = "\n"
"""Line ending used by every file except the CRLF ones."""

_UTF8: "Final[str]" = "utf-8"
"""Encoding every text file must use."""

_UTF16: "Final[str]" = "utf-16"
"""Encoding that is decoded and rewritten as UTF-8."""

_BOM_UTF8_NAME: "Final[str]" = "utf-8 with BOM"
"""Name of the problem reported for a file that starts with a UTF-8 BOM."""

_CRLF_EOL: "Final[str]" = "crlf"
"""Expected line ending of a file that ``.gitattributes`` marks as CRLF."""

_LF_EOL: "Final[str]" = "lf"
"""Expected line ending of a file that ``.gitattributes`` marks as LF."""

_GIT_ATTRIBUTES_EOL: "Final[str]" = "eol"
"""Git attribute that declares the expected line ending."""

_DESCRIPTION: "Final[str]" = "Check and normalize the encoding of every file tracked by Git."
"""One-line description shown by ``--help``."""

_EXIT_SUCCESS: "Final[int]" = 0
"""Exit code returned when the working tree is normalized."""

_EXIT_FAILURE: "Final[int]" = 1
"""Exit code returned when the working tree is not normalized."""

_EXIT_ERROR: "Final[int]" = 2
"""Exit code returned when Git or the file system failed."""


class EncodingChecker:
    """
    Check and normalize the encodings of the files tracked by Git.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed command line arguments; ``args.check`` selects the read-only
        mode that reports the problems instead of fixing them.

    """

    __slots__ = (
        "args",
        "expected",
        "paths",
    )

    def __init__(
        self,
        *,
        args: argparse.Namespace,
    ) -> None:
        self.args: Final[argparse.Namespace] = args

        try:
            self.paths: Final[list[str]] = self._tracked_files
            self.expected: Final[dict[str, str]] = self._expected_eols
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"cannot inspect the tracked files: {exc}", file=sys.stderr)
            sys.exit(_EXIT_ERROR)

    @property
    def _expected_eols(self) -> dict[str, str]:
        paths = self.paths
        stdin = b"".join(os.fsencode(path) + b"\x00" for path in paths)
        output = self.__run_git("check-attr", "-z", "--stdin", _GIT_ATTRIBUTES_EOL, stdin=stdin)
        fields = output.split(b"\x00")
        return {
            os.fsdecode(path): _CRLF_EOL if value.decode() == _CRLF_EOL else _LF_EOL
            for path, value in zip(fields[0::3], fields[2::3], strict=False)
        }

    @property
    def _tracked_files(self) -> list[str]:
        output = self.__run_git("ls-files", "-z")
        return [os.fsdecode(raw) for raw in output.split(b"\x00") if raw]

    def check(self) -> tuple[int, int]:
        """
        Check the tracked files and fix them unless ``--check`` is passed.

        Returns
        -------
        tuple[int, int]
            Number of files that need normalization and number of files that
            were fixed. Files that are not UTF-8 text and files that cannot be
            read or written are reported and counted, but never fixed, so the
            second number stays lower than the first one for them.

        """
        paths = self.paths
        found = 0
        fixed = 0

        for path in paths:
            eol = self.expected.get(path, _LF_EOL)

            try:
                problems = self._violations(path=path, expected_eol=eol)
            except UnicodeDecodeError:
                found += 1
                print(f"{path}: not UTF-8 text")
                continue
            except OSError as exc:
                found += 1
                print(f"{path}: cannot be read: {exc}", file=sys.stderr)
                continue

            if not problems:
                continue

            found += 1

            if self.args.check:
                print(f"{path}: {', '.join(problems)}")
                continue

            try:
                self._fix(path=path, expected_eol=eol)
            except OSError as exc:
                print(f"{path}: cannot be written: {exc}", file=sys.stderr)
                continue

            fixed += 1
            print(f"fixed {path}: {', '.join(problems)}")

        return found, fixed

    def _violations(
        self,
        *,
        path: str,
        expected_eol: str,
    ) -> list[str]:
        file = pathlib.Path(path)

        if not file.is_file():
            return []

        data = file.read_bytes()

        if not data:
            return []

        if _BINARY_MARKER in data and not data.startswith(_BOM_UTF16):
            return []

        text, encoding = self.__decode(data=data)
        return self.__get_problems(
            encoding=encoding,
            text=text,
            expected_eol=expected_eol,
        )

    def _fix(
        self,
        *,
        path: str,
        expected_eol: str,
    ) -> None:
        text, _ = self.__decode(data=pathlib.Path(path).read_bytes())
        normalized = text.replace(_CRLF, _LF).replace(_CR, _LF)

        if expected_eol == _CRLF_EOL:
            normalized = normalized.replace(_LF, _CRLF)

        pathlib.Path(path).write_bytes(data=normalized.encode(_UTF8))

    @staticmethod
    def __decode(
        *,
        data: bytes,
    ) -> tuple[str, str]:
        if data.startswith(_BOM_UTF8):
            return data.decode("utf-8-sig"), _BOM_UTF8_NAME
        if data.startswith(_BOM_UTF16):
            return data.decode(_UTF16), _UTF16
        return data.decode(_UTF8), _UTF8

    @staticmethod
    def __get_problems(
        *,
        encoding: str,
        text: str,
        expected_eol: str,
    ) -> list[str]:
        problems: list[str] = []

        if encoding != _UTF8:
            problems.append(encoding)

        crlf = text.count(_CRLF)
        lone_lf = text.count(_LF) - crlf
        lone_cr = text.count(_CR) - crlf

        if expected_eol == _CRLF_EOL:
            if lone_lf:
                problems.append(
                    "mixed line endings, expected CRLF" if crlf else "LF endings, expected CRLF",
                )
            if lone_cr:
                problems.append("CR endings, expected CRLF")
            return problems
        if crlf:
            problems.append(
                "mixed line endings, expected LF" if lone_lf else "CRLF endings, expected LF",
            )
        if lone_cr:
            problems.append("CR endings, expected LF")
        return problems

    @staticmethod
    def __run_git(
        *args: str,
        stdin: bytes = b"",
    ) -> bytes:
        return subprocess.run(
            args=[_GIT, *args],
            check=True,
            capture_output=True,
            input=stdin,
        ).stdout


def main() -> int:
    """
    Run the encoding check from the command line.

    Returns
    -------
    int
        Process exit code: ``0`` when every file is normalized, ``1`` when some
        files still need normalization, ``2`` when Git failed.

    """
    parser = argparse.ArgumentParser(description=_DESCRIPTION)
    parser.add_argument(
        "--check",
        action="store_true",
        help="report the files without modifying them",
    )
    args = parser.parse_args()
    found, fixed = EncodingChecker(args=args).check()

    if args.check:
        if not found:
            print("File encodings are OK")
            return _EXIT_SUCCESS
        print(f"{found} file(s) need normalization")
        return _EXIT_FAILURE
    if fixed:
        print(f"normalized {fixed} file(s)")
    if found > fixed:
        print(f"{found - fixed} file(s) could not be normalized", file=sys.stderr)
        return _EXIT_FAILURE
    if not fixed:
        print("File encodings are OK")
    return _EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())
