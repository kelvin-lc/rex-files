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
    checks: list[Check] = []

    # 1. Rex CLI & server connection
    rex_bin = which("rex")
    rex_connected = False
    if not rex_bin:
        checks.append(
            Check(
                name="rex",
                status="fail",
                detail="rex command not found on PATH",
                hint="Install Rex 1.0+ and run inside a Rex terminal pane.",
            )
        )
    else:
        try:
            whoami = json.loads(rex_run("whoami", "--json"))
            version = whoami.get("rex_version") or "unknown"
            rev = whoami.get("api_revision")
            suffix = f" (API rev {rev})" if rev is not None else ""
            checks.append(Check(name="rex", status="ok", detail=f"Rex {version}{suffix}"))
            rex_connected = True
        except (rex.RexError, ValueError, TypeError) as exc:
            checks.append(
                Check(
                    name="rex",
                    status="warn",
                    detail=f"rex found at {rex_bin}, but server unreachable ({exc})",
                    hint="Open Rex and verify `rex whoami --json` works.",
                )
            )

    # 2. Rex pane environment
    block = env.get("REX_BLOCK")
    if block:
        checks.append(Check(name="pane", status="ok", detail=f"REX_BLOCK={block}"))
    else:
        checks.append(
            Check(
                name="pane",
                status="warn",
                detail="REX_BLOCK is not set (running outside a Rex pane)",
                hint="Run `rex-files` inside a Rex terminal pane.",
            )
        )

    # 3. Shell auto-open & restore integration (zsh / bash)
    shell_name = Path(env.get("SHELL", "")).name
    zsh_configured = _file_contains(home / ".zshrc", "rex-files init zsh")
    bash_configured = _file_contains(home / ".bashrc", "rex-files init bash")
    auto_off = env.get("REX_FILES_AUTO") == "0"
    disabled_note = " (disabled via REX_FILES_AUTO=0)" if auto_off else ""

    if shell_name == "bash":
        if bash_configured:
            checks.append(
                Check(name="bash", status="ok", detail=f"configured in ~/.bashrc{disabled_note}")
            )
        elif zsh_configured:
            checks.append(
                Check(name="zsh", status="ok", detail=f"configured in ~/.zshrc{disabled_note}")
            )
        else:
            checks.append(
                Check(
                    name="bash",
                    status="warn",
                    detail="not configured in ~/.bashrc (auto-open & restore inactive)",
                    hint='Add to ~/.bashrc: [[ -n $REX_BLOCK ]] && eval "$(rex-files init bash)"',
                )
            )
    else:
        if zsh_configured:
            checks.append(
                Check(name="zsh", status="ok", detail=f"configured in ~/.zshrc{disabled_note}")
            )
        elif bash_configured:
            checks.append(
                Check(name="bash", status="ok", detail=f"configured in ~/.bashrc{disabled_note}")
            )
        else:
            checks.append(
                Check(
                    name="zsh",
                    status="warn",
                    detail="not configured in ~/.zshrc (auto-open & restore inactive)",
                    hint='Add to ~/.zshrc: [[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"',
                )
            )

    # 4. Native Rex picker action (`rex_files_pick`)
    picker_loaded = False
    if rex_connected:
        try:
            actions_out = rex_run("actions")
            picker_loaded = rex.PICK_ACTION in actions_out
        except rex.RexError:
            picker_loaded = False
    if picker_loaded:
        checks.append(
            Check(
                name="picker",
                status="ok",
                detail=f"{rex.PICK_ACTION} loaded (native Rex command-palette menu)",
            )
        )
    else:
        init_lua = Path(env.get("XDG_CONFIG_HOME", str(home / ".config"))) / "rex" / "init.lua"
        in_file = False
        try:
            in_file = rex.PICK_ACTION in init_lua.read_text(encoding="utf-8")
        except OSError:
            in_file = False
        if in_file and not rex_connected:
            checks.append(
                Check(
                    name="picker",
                    status="ok",
                    detail=f"{rex.PICK_ACTION} present in {init_lua}",
                )
            )
        elif in_file:
            checks.append(
                Check(
                    name="picker",
                    status="warn",
                    detail=f"{rex.PICK_ACTION} found in {init_lua}, but not loaded on server",
                    hint="Run `rex config reload` to activate the native picker.",
                )
            )
        else:
            checks.append(
                Check(
                    name="picker",
                    status="warn",
                    detail="native picker not configured (using in-app fallback modal)",
                    hint="Run: rex-files init lua >> ~/.config/rex/init.lua && rex config reload",
                )
            )

    # 5. Default external apps (macOS)
    if platform == "darwin":
        md_name = env.get("REX_FILES_MD_APP", DEFAULT_MD_APP)
        code_name = env.get("REX_FILES_CODE_APP", DEFAULT_CODE_APP)
        md_path = resolve(md_name) if md_name else None
        code_path = resolve(code_name) if code_name else None
        parts = [
            f"Markdown: {md_name} ({md_path or 'not found -> system default'})"
            if md_name
            else "Markdown: system default",
            f"Code: {code_name} ({code_path or 'not found -> system default'})"
            if code_name
            else "Code: system default",
        ]
        missing = (bool(md_name) and not md_path) or (bool(code_name) and not code_path)
        checks.append(
            Check(
                name="apps",
                status="warn" if missing else "ok",
                detail="; ".join(parts),
                hint=(
                    "Set REX_FILES_MD_APP / REX_FILES_CODE_APP (or leave empty for system default)."
                    if missing
                    else None
                ),
            )
        )

    # 6. Optional terminal previewers
    previewers: list[str] = []
    if which("bat"):
        previewers.append("bat")
    elif which("batcat"):
        previewers.append("batcat")
    if which("glow"):
        previewers.append("glow")
    if platform == "darwin" and which("qlmanage"):
        previewers.append("qlmanage")
    if previewers:
        checks.append(Check(name="preview", status="ok", detail=", ".join(previewers)))
    else:
        preview_hint = (
            "Optional: `brew install bat glow` for richer terminal previews."
            if platform == "darwin"
            else (
                "Optional: install `bat` (`batcat` on Debian/Ubuntu) or `glow` "
                "for richer terminal previews."
            )
        )
        checks.append(
            Check(
                name="preview",
                status="warn",
                detail="using less fallback (bat / glow not installed)",
                hint=preview_hint,
            )
        )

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
