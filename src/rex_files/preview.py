"""Choosing how to show a file the user clicked."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

MARKDOWN_SUFFIXES = frozenset({".md", ".markdown", ".mdx"})
# Non-binary documents that render far better in macOS Quick Look than as raw text.
RICH_PREVIEW_SUFFIXES = frozenset({".html", ".htm", ".svg", ".rtf", ".csv"})


def is_binary(path: Path) -> bool:
    """Whether PATH looks like a binary file (a NUL byte in its first 8 KiB)."""
    try:
        with path.open("rb") as f:
            return b"\0" in f.read(8192)
    except OSError:
        return False


def _macos_app_installed(app_name: str, home: Path | None = None) -> bool:
    user_apps = (home or Path.home()) / "Applications"
    return (Path("/Applications") / app_name).exists() or (user_apps / app_name).exists()


def should_use_quicklook(
    path: Path,
    *,
    platform: str = sys.platform,
    mode: str | None = None,
    which: Callable[[str], str | None] = shutil.which,
    app_installed: Callable[[str], bool] = _macos_app_installed,
) -> bool:
    """Whether left-clicking PATH should open in macOS Quick Look instead of a terminal split.

    Controlled by REX_FILES_PREVIEW:
    - "auto" (default): binary files, rich documents (.html/.svg/.csv/.rtf), Markdown when
      QLMarkdown is installed, and code/text when Syntax Highlight is installed.
    - "quicklook": always use Quick Look on macOS.
    - "terminal": keep terminal preview (bat/glow/less) for all text files; binary still
      uses Quick Look.
    """
    if is_binary(path):
        return True
    if platform != "darwin" or not which("qlmanage"):
        return False
    chosen = (mode if mode is not None else os.environ.get("REX_FILES_PREVIEW", "auto")).lower()
    if chosen == "terminal":
        return False
    if chosen == "quicklook":
        return True
    suffix = path.suffix.lower()
    if suffix in RICH_PREVIEW_SUFFIXES:
        return True
    if suffix in MARKDOWN_SUFFIXES:
        return app_installed("QLMarkdown.app")
    return app_installed("Syntax Highlight.app")


def preview_command(path: Path, which: Callable[[str], str | None] = shutil.which) -> list[str]:
    """A command that shows the text file PATH and stays open until q.

    The command names the file relative to its directory: the preview pane
    starts there, which keeps bat's header short. It must not exit on its own
    (no less -F), or the pane would close before the user reads it.
    """
    if path.suffix.lower() in MARKDOWN_SUFFIXES and which("glow"):
        return ["glow", "--pager", path.name]
    for bat in ("bat", "batcat"):
        if which(bat):
            return [bat, "--paging=always", "--pager=less -R", path.name]
    return ["less", "-R", path.name]


def open_quicklook(path: Path) -> subprocess.Popen[bytes]:
    """Show PATH in macOS Quick Look (or `rex open` elsewhere) and return the process."""
    if sys.platform == "darwin" and shutil.which("qlmanage"):
        command = ["qlmanage", "-p", str(path)]
    else:
        command = ["rex", "open", str(path)]
    return subprocess.Popen(
        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True
    )


def open_binary(path: Path) -> subprocess.Popen[bytes]:
    """Show a binary file such as an image or a PDF outside the terminal.

    On macOS this is Quick Look; elsewhere `rex open` hands the file to the
    default app on the computer running the Rex app.
    """
    return open_quicklook(path)
