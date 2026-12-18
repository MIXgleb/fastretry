"""Tests for the encoding check script."""

import argparse
import codecs
import importlib.util
import os
import subprocess
import sys
from pathlib import (
    Path,
)
from types import (
    ModuleType,
)
from typing import (
    TYPE_CHECKING,
)

import pytest
from pytest_mock import (
    MockerFixture,
)

if TYPE_CHECKING:
    from typing import (
        Final,
    )


_SCRIPT: "Final[Path]" = Path(__file__).resolve().parent.parent / "scripts" / "check_encodings.py"
"""Location of the script under test."""

_CLEAN: "Final[bytes]" = b"x = 1\n"
"""Content of a normalized UTF-8 file with LF line endings."""

_CYRILLIC: "Final[str]" = "\u043f\u0440\u0438\u0432\u0435\u0442\n"
"""Non-ASCII text that must survive the conversion to UTF-8."""


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_encodings", _SCRIPT)
    assert spec is not None
    assert spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _completed(stdout: bytes) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(args=["git"], returncode=0, stdout=stdout, stderr=b"")


class FakeGit:
    """
    Stand-in for Git that answers the two commands used by the checker.

    Starts with no tracked files and no configured attributes.
    """

    __slots__ = (
        "attributes",
        "error",
        "files",
    )

    def __init__(self) -> None:
        self.files: Final[list[str]] = []
        self.attributes: Final[dict[str, str]] = {}
        self.error: Final[BaseException | None] = None

    def run(
        self,
        *,
        args: list[str],
        **options: object,
    ) -> subprocess.CompletedProcess[bytes]:
        """
        Answer a Git command with canned ``-z`` terminated output.

        Returns
        -------
        subprocess.CompletedProcess[bytes]
            Completed process that holds the canned output of the command.

        """
        if self.error is not None:
            raise self.error

        if "ls-files" in args:
            return _completed(b"".join(os.fsencode(name) + b"\x00" for name in self.files))

        content = options.get("input", b"")
        assert isinstance(content, bytes)
        queried = [os.fsdecode(raw) for raw in content.split(b"\x00") if raw]
        return _completed(
            b"".join(
                os.fsencode(name)
                + b"\x00eol\x00"
                + self.attributes.get(name, "unspecified").encode()
                + b"\x00"
                for name in queried
            ),
        )


@pytest.fixture(name="checker")
def checker_fixture() -> ModuleType:
    return _load_script()


@pytest.fixture(name="git")
def git_fixture(
    checker: ModuleType,
    mocker: MockerFixture,
) -> FakeGit:
    fake = FakeGit()
    mocker.patch.object(checker.subprocess, "run", side_effect=fake.run)
    return fake


@pytest.fixture(name="repo")
def repo_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _write(
    repo: Path,
    name: str,
    data: bytes,
) -> None:
    """Write raw bytes to a file of the fixture repository."""
    (repo / name).write_bytes(data)


def _check(
    checker: ModuleType,
    *,
    check_only: bool,
) -> tuple[int, int]:
    args = argparse.Namespace(check=check_only)
    return checker.EncodingChecker(args=args).check()


def test_clean_repository(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
) -> None:
    _write(repo, "ok.py", _CLEAN)
    git.files = ["ok.py"]

    assert _check(checker, check_only=True) == (0, 0)
    assert _check(checker, check_only=False) == (0, 0)
    assert (repo / "ok.py").read_bytes() == _CLEAN


def test_reports_every_problem(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(repo, ".gitattributes", b"*.bat text eol=crlf\n")
    _write(repo, "bom.md", codecs.BOM_UTF8 + b"# title\n")
    _write(repo, "cr.py", b"a = 1\rb = 2\r")
    _write(repo, "crlf.py", b"a = 1\r\nb = 2\r\n")
    _write(repo, "mixed.py", b"a = 1\r\nb = 2\n")
    _write(repo, "plain.txt", _CLEAN)
    _write(repo, "utf16.txt", _CYRILLIC.encode("utf-16"))
    _write(repo, "win.bat", b"@echo off\necho hi\n")
    _write(repo, "win_cr.bat", b"@echo off\recho hi\r")
    _write(repo, "win_mixed.bat", b"@echo off\r\necho hi\n")
    git.files = [
        ".gitattributes",
        "bom.md",
        "cr.py",
        "crlf.py",
        "mixed.py",
        "plain.txt",
        "utf16.txt",
        "win.bat",
        "win_cr.bat",
        "win_mixed.bat",
    ]
    git.attributes = {"win.bat": "crlf", "win_cr.bat": "crlf", "win_mixed.bat": "crlf"}

    assert _check(checker, check_only=True) == (8, 0)
    assert capsys.readouterr().out.splitlines() == [
        "bom.md: utf-8 with BOM",
        "cr.py: CR endings, expected LF",
        "crlf.py: CRLF endings, expected LF",
        "mixed.py: mixed line endings, expected LF",
        "utf16.txt: utf-16",
        "win.bat: LF endings, expected CRLF",
        "win_cr.bat: CR endings, expected CRLF",
        "win_mixed.bat: mixed line endings, expected CRLF",
    ]


def test_fixes_the_files(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(repo, "bom.md", codecs.BOM_UTF8 + b"# title\n")
    _write(repo, "crlf.py", b"a = 1\r\n")
    _write(repo, "utf16.txt", _CYRILLIC.encode("utf-16"))
    _write(repo, "win.bat", b"@echo off\n")
    git.files = ["bom.md", "crlf.py", "utf16.txt", "win.bat"]
    git.attributes = {"win.bat": "crlf"}

    assert _check(checker, check_only=False) == (4, 4)
    assert (repo / "bom.md").read_bytes() == b"# title\n"
    assert (repo / "crlf.py").read_bytes() == b"a = 1\n"
    assert (repo / "utf16.txt").read_bytes() == _CYRILLIC.encode()
    assert (repo / "win.bat").read_bytes() == b"@echo off\r\n"
    assert capsys.readouterr().out.splitlines()[-1] == "fixed win.bat: LF endings, expected CRLF"
    assert _check(checker, check_only=True) == (0, 0)


def test_binary_empty_and_untracked_files_are_skipped(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(repo, "bin.dat", b"\x00\x01\x02")
    _write(repo, "empty.txt", b"")
    _write(repo, "untracked.py", b"a = 1\r\n")
    git.files = ["bin.dat", "empty.txt"]

    assert _check(checker, check_only=True) == (0, 0)
    assert not capsys.readouterr().out


def test_not_utf8_text_is_reported_but_never_fixed(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data = _CYRILLIC.encode("cp1251")
    _write(repo, "latin.md", data)
    git.files = ["latin.md"]

    assert _check(checker, check_only=False) == (1, 0)
    assert (repo / "latin.md").read_bytes() == data
    assert capsys.readouterr().out.splitlines() == ["latin.md: not UTF-8 text"]


def test_unreadable_file_is_reported(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    mocker: MockerFixture,
) -> None:
    _write(repo, "ok.py", _CLEAN)
    git.files = ["ok.py"]
    mocker.patch.object(Path, "read_bytes", side_effect=OSError("denied"))

    assert _check(checker, check_only=True) == (1, 0)
    assert "ok.py: cannot be read: denied" in capsys.readouterr().err


def test_unwritable_file_is_reported(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    mocker: MockerFixture,
) -> None:
    _write(repo, "crlf.py", b"a = 1\r\n")
    git.files = ["crlf.py"]
    mocker.patch.object(Path, "write_bytes", side_effect=OSError("denied"))

    assert _check(checker, check_only=False) == (1, 0)
    assert "crlf.py: cannot be written: denied" in capsys.readouterr().err


@pytest.mark.usefixtures("repo")
def test_missing_git_exits_with_error(
    checker: ModuleType,
    git: FakeGit,
    capsys: pytest.CaptureFixture[str],
) -> None:
    git.error = FileNotFoundError("git")

    with pytest.raises(SystemExit) as excinfo:
        checker.EncodingChecker(args=argparse.Namespace(check=True))

    assert excinfo.value.code == 2
    assert "cannot inspect the tracked files" in capsys.readouterr().err


@pytest.mark.usefixtures("repo")
def test_failing_git_exits_with_error(
    checker: ModuleType,
    git: FakeGit,
    capsys: pytest.CaptureFixture[str],
) -> None:
    git.error = subprocess.CalledProcessError(returncode=1, cmd="git")

    with pytest.raises(SystemExit) as excinfo:
        checker.EncodingChecker(args=argparse.Namespace(check=True))

    assert excinfo.value.code == 2
    assert "cannot inspect the tracked files" in capsys.readouterr().err


def test_main_check_mode(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write(repo, "crlf.py", b"a = 1\r\n")
    git.files = ["crlf.py"]
    monkeypatch.setattr(sys, "argv", ["check_encodings.py", "--check"])

    assert checker.main() == 1
    assert capsys.readouterr().out.splitlines() == [
        "crlf.py: CRLF endings, expected LF",
        "1 file(s) need normalization",
    ]


def test_main_fix_mode(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write(repo, "crlf.py", b"a = 1\r\n")
    git.files = ["crlf.py"]
    monkeypatch.setattr(sys, "argv", ["check_encodings.py"])

    assert checker.main() == 0
    assert capsys.readouterr().out.splitlines() == [
        "fixed crlf.py: CRLF endings, expected LF",
        "normalized 1 file(s)",
    ]
    assert (repo / "crlf.py").read_bytes() == b"a = 1\n"


@pytest.mark.usefixtures("repo", "git")
def test_main_clean_tree(
    checker: ModuleType,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["check_encodings.py", "--check"])
    assert checker.main() == 0
    assert capsys.readouterr().out == "File encodings are OK\n"

    monkeypatch.setattr(sys, "argv", ["check_encodings.py"])
    assert checker.main() == 0
    assert capsys.readouterr().out == "File encodings are OK\n"


def test_main_fails_when_a_file_cannot_be_fixed(
    checker: ModuleType,
    git: FakeGit,
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write(repo, "latin.md", _CYRILLIC.encode("cp1251"))
    git.files = ["latin.md"]
    monkeypatch.setattr(sys, "argv", ["check_encodings.py"])

    assert checker.main() == 1
    captured = capsys.readouterr()
    assert captured.out.splitlines() == ["latin.md: not UTF-8 text"]
    assert captured.err.splitlines() == ["1 file(s) could not be normalized"]
