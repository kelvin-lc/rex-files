"""Showing a file without opening an editor: a terminal pager or Quick Look."""

from __future__ import annotations

import shutil
import stat
import subprocess
from collections.abc import Callable
from pathlib import Path

MARKDOWN_SUFFIXES = frozenset({".md", ".markdown", ".mdx"})


def is_binary(path: Path) -> bool:
    """Whether PATH looks like a binary file (non-regular, or a NUL byte in its first 8 KiB)."""
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return True
        with path.open("rb") as f:
            return b"\0" in f.read(8192)
    except OSError:
        return False


def preview_command(path: Path, which: Callable[[str], str | None] = shutil.which) -> list[str]:
    """A command that shows the text file PATH and stays open until q.

    The command names the file relative to its directory: the preview pane
    starts there, which keeps bat's header short. It must not exit on its own
    (no less -F), or the pane would close before the user reads it.
    """
    name = f"./{path.name}" if path.name.startswith("-") else path.name  # not an option
    if path.suffix.lower() in MARKDOWN_SUFFIXES and (glow := which("glow")):
        return [glow, "--pager", name]
    for bat in ("bat", "batcat"):
        if resolved := which(bat):
            return [resolved, "--paging=always", "--pager=less -R", name]
    return [which("less") or "less", "-R", name]


def open_quicklook(path: Path) -> subprocess.Popen[bytes]:
    """Show PATH in macOS Quick Look and return the process."""
    return subprocess.Popen(
        ["qlmanage", "-p", str(path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
