"""Exclusive creation under a trusted root; avoid following swapped symlinks."""
from __future__ import annotations

import os
from pathlib import Path


_HAS_DIRFD = (
    os.open in os.supports_dir_fd and os.mkdir in os.supports_dir_fd
    and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")
)


def exclusive_create(root: Path, relative: str, content: str, *,
                     directory_mode: int = 0o777, file_mode: int = 0o666) -> None:
    """Create a new file, never replace one. POSIX traversal uses directory FDs.

    The root itself must be a trusted, resolved directory. Windows and other
    platforms without dir_fd use repeated symlink checks, not a concurrent
    adversary guarantee. This helper is not a filesystem sandbox.
    """
    location = Path(relative)
    parts = location.parts
    if location.is_absolute() or not parts or ".." in parts:
        raise ValueError("Invalid relative output path")
    if _HAS_DIRFD:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        parent = os.open(root, flags)
        try:
            for component in parts[:-1]:
                try:
                    os.mkdir(component, mode=directory_mode, dir_fd=parent)
                except FileExistsError:
                    pass
                child = os.open(component, flags, dir_fd=parent)
                os.close(parent)
                parent = child
            fd = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         file_mode, dir_fd=parent)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
        finally:
            os.close(parent)
        return

    target = root / location
    parent_path = root
    for component in parts[:-1]:
        parent_path /= component
        parent_path.mkdir(mode=directory_mode, exist_ok=True)
        if parent_path.is_symlink() or not parent_path.resolve().is_relative_to(root):
            raise OSError("Unsafe output directory")
    if target.is_symlink() or not target.resolve().is_relative_to(root):
        raise OSError("Unsafe output file")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, file_mode)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
