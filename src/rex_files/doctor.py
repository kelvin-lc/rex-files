"""Environment and integration diagnostics for `rex-files doctor`."""

from __future__ import annotations

import json
import os
import shutil
import sys
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from rex_files import __version__, rex
from rex_files.actions import DEFAULT_CODE_APP, DEFAULT_MD_APP, resolve_macos_app

Status = Literal["ok", "warn", "fail"]

STATUS_ICONS: dict[Status, str] = {
    "ok": "✓",
    "warn": "!",
    "fail": "✗",
}


@dataclass(frozen=True)
class Check:
    """Single diagnostic result."""

    name: str
    status: Status
    detail: str
    hint: str | None = None


def _default_rex_run(*args: str) -> str:
    return rex.run(*args, check=True, timeout=5)


def _file_contains(path: Path, needle: str) -> bool:
    try:
        return needle in path.read_text(encoding="utf-8")
    except OSError:
        return False


def _check_rex(which: Callable[[str], str | None], rex_run: Callable[..., str]) -> Check:
    """The Rex CLI and its connection to the server; "ok" means connected."""
    rex_bin = which("rex")
    if not rex_bin:
        return Check(
            name="rex",
            status="fail",
            detail="rex command not found on PATH",
            hint="Install Rex 1.0+ and run inside a Rex terminal pane.",
        )
    try:
        whoami = json.loads(rex_run("whoami", "--json"))
        version = whoami.get("rex_version") or "unknown"
        rev = whoami.get("api_revision")
    except (rex.RexError, ValueError, TypeError, AttributeError) as exc:
        return Check(
            name="rex",
            status="warn",
            detail=f"rex found at {rex_bin}, but server unreachable ({exc})",
            hint="Open Rex and verify `rex whoami --json` works.",
        )
    suffix = f" (API rev {rev})" if rev is not None else ""
    return Check(name="rex", status="ok", detail=f"Rex {version}{suffix}")


def _check_pane(env: Mapping[str, str]) -> Check:
    block = env.get("REX_BLOCK")
    if block:
        return Check(name="pane", status="ok", detail=f"REX_BLOCK={block}")
    return Check(
        name="pane",
        status="warn",
        detail="REX_BLOCK is not set (running outside a Rex pane)",
        hint="Run `rex-files` inside a Rex terminal pane.",
    )


def _check_shell(env: Mapping[str, str], home: Path) -> Check:
    """Auto-open and restore in the user's shell, or else in the other one we support."""
    shells = ["zsh", "bash"]
    if Path(env.get("SHELL", "")).name == "bash":
        shells.reverse()
    disabled = " (disabled via REX_FILES_AUTO=0)" if env.get("REX_FILES_AUTO") == "0" else ""
    block = env.get("REX_BLOCK")
    if block and env.get("_REX_FILES_PANE") == block:
        return Check(name=shells[0], status="ok", detail=f"active in this pane{disabled}")
    for shell in shells:
        if _file_contains(home / f".{shell}rc", f"rex-files init {shell}"):
            return Check(name=shell, status="ok", detail=f"configured in ~/.{shell}rc{disabled}")
    shell = shells[0]
    line = f'[[ -n $REX_BLOCK ]] && eval "$(rex-files init {shell})"'
    return Check(
        name=shell,
        status="warn",
        detail=f"not configured in ~/.{shell}rc (auto-open & restore inactive)",
        hint=f"Add to ~/.{shell}rc: {line}",
    )


def _check_picker(
    env: Mapping[str, str], home: Path, connected: bool, rex_run: Callable[..., str]
) -> Check:
    """The native picker: loaded by the server, or at least present in init.lua."""
    if connected:
        try:
            if rex.PICK_ACTION in rex_run("actions"):
                detail = f"{rex.PICK_ACTION} loaded (native Rex command-palette menu)"
                return Check(name="picker", status="ok", detail=detail)
        except rex.RexError:
            pass
    init_lua = Path(env.get("XDG_CONFIG_HOME") or (home / ".config")) / "rex" / "init.lua"
    if not _file_contains(init_lua, rex.PICK_ACTION):
        return Check(
            name="picker",
            status="warn",
            detail="native picker not configured (using in-app fallback modal)",
            hint="Run: rex-files init lua >> ~/.config/rex/init.lua && rex config reload",
        )
    if not connected:
        return Check(name="picker", status="ok", detail=f"{rex.PICK_ACTION} present in {init_lua}")
    return Check(
        name="picker",
        status="warn",
        detail=f"{rex.PICK_ACTION} found in {init_lua}, but not loaded on server",
        hint="Run `rex config reload` to activate the native picker.",
    )


def _check_apps(env: Mapping[str, str], resolve: Callable[[str], str | None]) -> Check:
    """The macOS apps that files open in."""
    parts = []
    missing = False
    for kind, app in (
        ("Markdown", env.get("REX_FILES_MD_APP", DEFAULT_MD_APP)),
        ("Code", env.get("REX_FILES_CODE_APP", DEFAULT_CODE_APP)),
    ):
        path = resolve(app) if app else None
        missing = missing or bool(app and not path)
        shown = f"{app} ({path or 'not found -> system default'})" if app else "system default"
        parts.append(f"{kind}: {shown}")
    hint = "Set REX_FILES_MD_APP / REX_FILES_CODE_APP (or leave empty for system default)."
    return Check(
        name="apps",
        status="warn" if missing else "ok",
        detail="; ".join(parts),
        hint=hint if missing else None,
    )


def _check_previewers(platform: str, which: Callable[[str], str | None]) -> Check:
    """Optional tools for previews."""
    macos = platform == "darwin"
    bat = next((name for name in ("bat", "batcat") if which(name)), None)
    found = [bat] if bat else []
    found += [name for name in ("glow", *(["qlmanage"] if macos else [])) if which(name)]
    if found:
        return Check(name="preview", status="ok", detail=", ".join(found))
    return Check(
        name="preview",
        status="warn",
        detail="using less fallback (bat / glow not installed)",
        hint=(
            "Optional: `brew install bat glow` for richer terminal previews."
            if macos
            else "Optional: install `bat` (`batcat` on Debian/Ubuntu) or `glow` "
            "for richer terminal previews."
        ),
    )


def run_checks(
    *,
    env: Mapping[str, str] | None = None,
    platform: str = sys.platform,
    home: Path | None = None,
    which: Callable[[str], str | None] = shutil.which,
    rex_run: Callable[..., str] = _default_rex_run,
    resolve_app: Callable[[str], str | None] | None = None,
) -> list[Check]:
    """Collect diagnostic checks without side effects."""
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    resolve = resolve_app or (lambda name: resolve_macos_app(name, home=home))
    rex_check = _check_rex(which, rex_run)
    checks = [
        rex_check,
        _check_pane(env),
        _check_shell(env, home),
        _check_picker(env, home, rex_check.status == "ok", rex_run),
    ]
    if platform == "darwin":
        checks.append(_check_apps(env, resolve))
    checks.append(_check_previewers(platform, which))
    return checks


def format_report(
    checks: list[Check], *, as_json: bool = False, platform: str = sys.platform
) -> str:
    """Render diagnostic checks as plain text or JSON."""
    ok = all(c.status != "fail" for c in checks)
    if as_json:
        return json.dumps(
            {
                "version": __version__,
                "platform": platform,
                "ok": ok,
                "checks": [asdict(c) for c in checks],
            },
            indent=2,
        )
    lines = [f"rex-files {__version__} ({platform})"]
    for check in checks:
        icon = STATUS_ICONS[check.status]
        lines.append(f"  {icon} {check.name:<8} {check.detail}")
        if check.hint:
            lines.append(f"             -> {check.hint}")
    return "\n".join(lines)
