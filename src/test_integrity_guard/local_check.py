"""Read-only local Git comparison for tig check; no staging or test execution."""
from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
from pathlib import Path, PurePosixPath

from . import __version__
from .cli import _parser, _run_scan

_MAX_BYTES = 12 * 1024 * 1024
_MAX_NEW_FILES = 1000
_TIMEOUT = 15


class LocalCheckError(Exception):
    """The local comparison could not be completed safely."""


def _git(cwd: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-c", "core.quotePath=true", "-C", str(cwd), *args],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=_TIMEOUT, check=False,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LocalCheckError("Git could not complete the local comparison.") from exc
    if result.returncode or len(result.stdout) > _MAX_BYTES:
        raise LocalCheckError("Git could not read the local changes or exceeded the size limit.")
    return result.stdout


def _quote_path(path: str) -> str:
    # Use Git's C-quoted byte form, understood by the existing diff parser.
    return '"' + "".join(chr(b) if 32 <= b < 127 and b not in (34, 92)
                         else f"\\{b:03o}" for b in path.encode("utf-8")) + '"'


def _read_regular(root: Path, relative: str, remaining: int) -> bytes:
    parts = PurePosixPath(relative).parts
    if not parts or relative.startswith("/") or any(p in (".", "..", ".git") for p in parts):
        raise LocalCheckError("Unsafe path in untracked files.")
    # On POSIX each ancestor is pinned and symlinks are refused; no unsafe
    # fallback on platforms without these primitives.
    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise LocalCheckError("Safely reading new files is unavailable on this platform; stage them and retry.")
    parent = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > remaining:
                raise LocalCheckError("A new file is not a regular file or exceeds the size limit.")
            data = stream.read(remaining + 1)
            if len(data) > remaining:
                raise LocalCheckError("New files exceed the local size limit.")
            return data
    finally:
        os.close(parent)


def _new_patch(path: str, data: bytes) -> str:
    a, b = _quote_path("a/" + path), _quote_path("b/" + path)
    header = f"diff --git {a} {b}\nnew file mode 100644\n"
    if b"\x00" in data:
        return header + f"Binary files /dev/null and {b} differ\n"
    text = data.decode("utf-8")
    if not text:
        return header
    lines = text.split("\n")
    if text.endswith("\n"):
        lines.pop()
    patch = header + f"--- /dev/null\n+++ {b}\n@@ -0,0 +1,{len(lines)} @@\n"
    patch += "".join("+" + line + "\n" for line in lines)
    if not text.endswith("\n"):
        patch += "\\ No newline at end of file\n"
    return patch


def working_diff(cwd: Path, baseline: str = "HEAD") -> tuple[str, str]:
    root_bytes = _git(cwd, "rev-parse", "--show-toplevel")
    if not root_bytes.endswith(b"\n"):
        raise LocalCheckError("Git did not identify a repository.")
    root = Path(os.fsdecode(root_bytes[:-1])).resolve()
    head = _git(root, "rev-parse", "--verify", "--end-of-options", baseline + "^{commit}").decode("ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head):
        raise LocalCheckError("No committed baseline is available.")
    raw = _git(root, "diff", "--no-ext-diff", "--no-textconv", "--no-color",
               "--src-prefix=a/", "--dst-prefix=b/", "-M", "--unified=10", head, "--")
    staged = _git(root, "diff", "--cached", "--no-ext-diff", "--no-textconv", "--no-color",
                  "--src-prefix=a/", "--dst-prefix=b/", "-M", "--unified=10", head, "--")
    # Conflicts are not a trustworthy final worktree state.
    if _git(root, "ls-files", "--unmerged", "-z"):
        raise LocalCheckError("Resolve Git conflicts before checking.")
    names = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    if names and not names.endswith(b"\x00"):
        raise LocalCheckError("Git returned incomplete untracked paths.")
    paths = names.decode("utf-8").split("\x00")[:-1]
    if len(paths) > _MAX_NEW_FILES:
        raise LocalCheckError("Too many new files for a safe local check.")
    chunks = [raw.decode("utf-8")]
    remaining = _MAX_BYTES - len(raw) - (len(staged) if staged != raw else 0)
    if remaining < 0:
        raise LocalCheckError("Local changes exceed the review limit.")
    for path in paths:
        data = _read_regular(root, path, remaining)
        patch = _new_patch(path, data)
        remaining -= len(patch.encode("utf-8"))
        if remaining < 0:
            raise LocalCheckError("Local changes exceed the review limit.")
        chunks.append(patch)
    return "".join(chunks), staged.decode("utf-8")


def copy_message(message: str, lang: str) -> None:
    if not message:
        return
    try:
        if sys.platform != "darwin":
            raise OSError("macOS only")
        subprocess.run(["/usr/bin/pbcopy"], input=message.encode("utf-8"),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=5, check=True)
    except (OSError, subprocess.SubprocessError):
        print("Не удалось скопировать сообщение; скопируй его вручную." if lang == "ru"
              else "Could not copy the message; copy it manually.", file=sys.stderr)
    else:
        print("Сообщение скопировано." if lang == "ru" else "Message copied.", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--version"]:
        print(f"tig {__version__}")
        return 0
    if args in ([], ["--help"], ["-h"]):
        print("Usage: tig check [--lang ru|en] [--mode quiet|strict] [--format text|json|github] [--copy]")
        print("Checks staged and current Git worktree changes against HEAD, including safe new non-ignored files.")
        return 0
    if args[0] != "check":
        print("Usage: tig check [options]", file=sys.stderr)
        return 2
    parsed = _parser(local=True).parse_args(args[1:])
    if parsed.copy and parsed.format != "text":
        print("--copy requires text output.", file=sys.stderr)
        return 2
    try:
        diff, staged = working_diff(Path.cwd())
    except (LocalCheckError, OSError, UnicodeError, ValueError, OverflowError, RecursionError):
        print("ОШИБКА: не удалось безопасно проверить все изменения. Нужен Git-проект с коммитом; проверь новые файлы, конфликты и размер изменений."
              if parsed.lang == "ru" and parsed.format == "text" else
              "error: unable to safely check all changes; ensure a committed Git baseline, safe new files, no conflicts, and bounded UTF-8 changes.", file=sys.stderr)
        return 2
    return _run_scan(parsed, diff, staged)
