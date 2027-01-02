"""Working out which directory the shell in the followed pane is in.

Rex offers two sources, and they can disagree:

- `pwd_changed`: the directory a program reports itself (OSC 7, 9, or 1337), as
  most shells do at every prompt. It is the path the user sees, so symlinks are
  kept, but a program on another machine (over ssh) reports paths too.
- `process_changed`: the working directory of whatever runs in the foreground,
  with symlinks resolved. It is always there, but a command or a subshell may
  run somewhere else than the shell that started it.

So a shell's own report wins, and the working directory of the process stands in
only for shells that never report, such as the default bash on Linux.
"""

from __future__ import annotations

import socket
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from rex_files import rex

SHELLS = frozenset(
    {"ash", "bash", "csh", "dash", "elvish", "fish", "ksh"}
    | {"mksh", "nu", "pwsh", "sh", "tcsh", "zsh"}
)


def split_report(pwd: str) -> tuple[str, Path]:
    """Split a directory a terminal reported into a host name ("" if none) and a path.

    OSC 7 reports a file://host/path URL with %XX escapes; OSC 9 and OSC 1337
    report a plain path.
    """
    if pwd.startswith("file://"):
        host, _, path = pwd.removeprefix("file://").partition("/")
        return host, Path("/" + unquote(path))
    return "", Path(pwd)


def _machine(host: str) -> str:
    """HOST without its domain: a Mac is mac.lan on one network, mac.local on another."""
    return host.split(".")[0].lower()


def is_dir(path: Path) -> bool:
    """Whether PATH is a directory we may look at."""
    try:
        return path.is_dir()
    except OSError:
        return False


def _same_dir(a: Path, b: Path) -> bool:
    try:
        return a.samefile(b)
    except OSError:
        return False


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


class DirectoryTracker:
    """Follows the directory of the shell in one pane, event by event."""

    def __init__(self, current: Path | None = None, hostname: str | None = None) -> None:
        self.current = current
        self._machine = _machine(hostname or socket.gethostname())
        # The shells running inside each other in the pane, outermost first, as
        # (pid, argv0), and the pids of those that report their own directory.
        self._shells: list[tuple[int, str]] = []
        self._reporting: set[int] = set()

    def start(self, report: dict[str, Any], process: dict[str, Any]) -> Path | None:
        """Set the directory from the pane's `pwd` and `process` methods."""
        foreground, child = _dict(process.get("foreground")), _dict(process.get("child"))
        inside_out = [foreground, *map(_dict, process.get("ancestors") or []), child]
        chain = [p for p in reversed(inside_out) if p and p.get("name") != "login"]
        for i, entry in enumerate(chain):
            # Whatever the pane was started with counts as its shell, known or not.
            if self._enter_shell(entry, known=i == 0) or self.current is None:
                self._move(self._process_cwd(entry))
        reported = self._reported(report)
        # An outer shell's last report says nothing about a shell inside it.
        if not self._shells or self._shells[-1][0] in self._reporting:
            self._move(reported)
        return self.current

    def update(self, payload: dict[str, Any]) -> Path | None:
        """Take in a Rex block event; return the new directory if the shell moved."""
        name, inner = payload.get("name"), _dict(payload.get("payload"))
        if name == "pwd_changed":
            return self._move(self._reported(inner))
        if name == "process_changed":
            foreground = _dict(inner.get("foreground"))
            if self._enter_shell(foreground) and foreground["pid"] not in self._reporting:
                return self._move(self._process_cwd(foreground))
        return None

    def _move(self, path: Path | None) -> Path | None:
        if path is None or path == self.current or not is_dir(path):
            return None
        self.current = path
        return path

    def _reported(self, report: dict[str, Any]) -> Path | None:
        """The directory in a `pwd` report, unless it is one on another machine."""
        pwd, owner = report.get("pwd"), _dict(report.get("owner"))
        if not isinstance(pwd, str) or not pwd:
            return None
        if owner.get("name") == "ssh":
            # Whatever ssh reports is a remote path, even without a host name.
            return None
        host, path = split_report(pwd)
        # A shell keeps the host name it started with, which a change of network
        # can outdate, but a shell that runs here always reports a local path.
        is_local = _machine(host) in ("", "localhost", self._machine)
        if not is_local and owner.get("name") not in SHELLS:
            return None
        if "pid" in owner:
            self._reporting.add(owner["pid"])
        elif self._shells:
            self._reporting.add(self._shells[-1][0])
        return path

    def _process_cwd(self, process: dict[str, Any]) -> Path | None:
        """The working directory of PROCESS, unless it is the current one by another name."""
        cwd = process.get("cwd")
        if not isinstance(cwd, str) or not cwd:
            return None
        path = Path(cwd)
        return None if self.current and _same_dir(path, self.current) else path

    def _enter_shell(self, process: dict[str, Any], known: bool = False) -> bool:
        """Whether PROCESS is a shell to follow: one seen before, or one inside it.

        A subshell, as in `(cd build && make)`, is a copy of its shell with the
        same argv0 and another pid. It is part of a command, so it is not followed.
        """
        pid, argv0 = process.get("pid"), process.get("argv0") or process.get("name") or ""
        if pid is None:
            return False
        for depth, (shell, name) in enumerate(self._shells):
            if shell == pid:
                del self._shells[depth + 1 :]  # the shells inside this one have ended
                if argv0 != name:
                    # `exec <other-shell>` replaced the process in place.
                    self._shells[depth] = (pid, argv0)
                    self._reporting.discard(pid)
                return True
        if not known and process.get("name") not in SHELLS:
            return False
        if any(argv0 == name for _, name in self._shells):
            return False
        self._shells.append((pid, argv0))
        return True


def track(block: str) -> DirectoryTracker:
    """Start following the shell in the pane BLOCK."""
    tracker = DirectoryTracker()
    tracker.start(rex.block_call(block, "pwd"), rex.block_call(block, "process"))
    return tracker
