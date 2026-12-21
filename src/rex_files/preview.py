"""Choosing how to show a file the user clicked."""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

MARKDOWN_SUFFIXES = frozenset({".md", ".markdown", ".mdx"})


def is_binary(path: Path) -> bool:
    """Whether PATH looks like a binary file (a NUL byte in its first 8 KiB)."""
    try:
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
    if path.suffix.lower() in MARKDOWN_SUFFIXES and which("glow"):
        return ["glow", "--pager", path.name]
    if which("bat"):
        return ["bat", "--paging=always", "--pager=less -R", path.name]
    return ["less", "-R", path.name]


def open_binary(path: Path) -> None:
    """Show a binary file such as an image or a PDF outside the terminal.

    On macOS this is Quick Look; elsewhere `rex open` hands the file to the
    default app on the computer running the Rex app.
    """
    if sys.platform == "darwin" and shutil.which("qlmanage"):
        command = ["qlmanage", "-p", str(path)]
    else:
        command = ["rex", "open", str(path)]
    subprocess.Popen(
        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True
    )
