"""Context-menu actions and macOS application discovery for files and folders."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from rex_files import rex
from rex_files.preview import MARKDOWN_SUFFIXES, is_binary, open_quicklook

# Default macOS apps for Spacebar quick-open (overridable via env vars).
DEFAULT_MD_APP = "Typora"
DEFAULT_CODE_APP = "Zed"

# Apps prioritized at the top of the "Open with" menu (in order, after default app).
PREFERRED_APP_ORDER: tuple[str, ...] = (
    "Zed",
    "Typora",
    "Cursor",
    "Visual Studio Code",
    "Obsidian",
    "Sublime Text",
    "ONLYOFFICE",
    "Preview",
    "Skim",
    "Google Chrome",
    "Brave Browser",
    "Safari",
    "Warp",
    "Orca",
    "Xcode",
    "TextEdit",
    "iTerm",
)

# Installed apps we make sure remain available even if macOS doesn't register an
# extension (for example `.gitignore` or extensionless text files).
TEXT_EXTRA_APPS: tuple[str, ...] = ("Zed", "Cursor", "Visual Studio Code", "Sublime Text")
MARKDOWN_EXTRA_APPS: tuple[str, ...] = ("Typora", "Zed", "Cursor", "Visual Studio Code")
DIR_EXTRA_APPS: tuple[str, ...] = ("Zed", "Typora", "Cursor", "Visual Studio Code", "Warp")

# Apps that should not appear as "Open with" editors (Finder has a dedicated top entry;
# Quick Look host apps only configure extensions rather than editing documents).
EXCLUDED_APP_NAMES = frozenset({"Finder", "QLMarkdown", "Syntax Highlight"})

EDITOR_APP_NAMES = frozenset({"Zed", "Cursor", "Visual Studio Code", "Sublime Text", "Xcode"})
BROWSER_APP_NAMES = frozenset({"Safari", "Google Chrome", "Brave Browser", "Firefox", "Arc"})
TERMINAL_APP_NAMES = frozenset({"Warp", "iTerm", "Terminal", "Ghostty", "Rex", "Orca"})

_JXA_LIST_APPS = """
ObjC.import("AppKit");
function run(argv) {
  var url = $.NSURL.fileURLWithPath(argv[0]);
  var ws = $.NSWorkspace.sharedWorkspace;
  var def = ws.URLForApplicationToOpenURL(url);
  var urls = ws.URLsForApplicationsToOpenURL(url);
  var apps = [];
  if (urls && !urls.isNil()) {
    for (var i = 0; i < urls.count; i++) {
      apps.push(ObjC.unwrap(urls.objectAtIndex(i).path));
    }
  }
  return JSON.stringify({
    default: def && !def.isNil() ? ObjC.unwrap(def.path) : null,
    apps: apps
  });
}
"""


@dataclass(frozen=True)
class AppInfo:
    """An application that can open a file or directory."""

    name: str
    path: str
    is_default: bool = False


def _app_name(app_path: str) -> str:
    name = Path(app_path).name
    return name[:-4] if name.endswith(".app") else name


def _is_clean_app_path(app_path: str, home: Path | None = None) -> bool:
    """Keep top-level apps from standard macOS application folders.

    Drops nested helper bundles (like Xcode.app/Contents/Applications/Instruments.app)
    and updater caches inside Library/Application Support.
    """
    if not app_path.endswith(".app") or ".app/" in app_path:
        return False
    parent = Path(app_path).parent
    user_apps = (home or Path.home()) / "Applications"
    allowed_parents = (
        Path("/Applications"),
        Path("/System/Applications"),
        Path("/System/Applications/Utilities"),
        Path("/System/Library/CoreServices"),
        user_apps,
    )
    return parent in allowed_parents


def resolve_macos_app(app: str, home: Path | None = None) -> str | None:
    """Resolve an app name (e.g. 'Zed') or `.app` path to an installed bundle path."""
    if not app:
        return None
    if "/" in app:
        candidate = Path(app).expanduser()
        return str(candidate) if candidate.exists() else None
    name = app[:-4] if app.endswith(".app") else app
    roots = (
        Path("/Applications"),
        (home or Path.home()) / "Applications",
        Path("/System/Applications"),
    )
    for root in roots:
        candidate = root / f"{name}.app"
        if candidate.exists():
            return str(candidate)
    return None


def installed_app_paths(names: Sequence[str], home: Path | None = None) -> list[str]:
    """Resolve installed macOS `.app` bundle paths for the given app names."""
    found: list[str] = []
    for name in names:
        resolved = resolve_macos_app(name, home=home)
        if resolved:
            found.append(resolved)
    return found


def smart_open_command(
    path: Path,
    *,
    is_binary_file: bool | None = None,
    platform: str = sys.platform,
    md_app: str | None = None,
    code_app: str | None = None,
    resolve_app: Callable[[str], str | None] = resolve_macos_app,
) -> list[str]:
    """Choose the default external-open command for Spacebar on a file.

    On macOS: Markdown -> Typora (REX_FILES_MD_APP), other text/code -> Zed
    (REX_FILES_CODE_APP), binary files and fallback -> system default (`open`).
    Set either env var to empty string to use the macOS system default instead.
    """
    if platform != "darwin":
        return ["rex", "open", str(path)]
    binary = is_binary(path) if is_binary_file is None else is_binary_file
    if not binary:
        if path.suffix.lower() in MARKDOWN_SUFFIXES:
            chosen = (
                md_app if md_app is not None else os.environ.get("REX_FILES_MD_APP", DEFAULT_MD_APP)
            )
        else:
            chosen = (
                code_app
                if code_app is not None
                else os.environ.get("REX_FILES_CODE_APP", DEFAULT_CODE_APP)
            )
        if chosen:
            app_path = resolve_app(chosen)
            if app_path:
                return ["open", "-a", app_path, str(path)]
    return ["open", str(path)]


def open_smart_default(path: Path) -> subprocess.Popen[bytes]:
    """Open PATH with the smart default external application."""
    return _spawn_detached(smart_open_command(path))


def filter_and_rank_apps(
    raw_apps: Sequence[str],
    default_app: str | None,
    *,
    extra_apps: Sequence[str] = (),
    home: Path | None = None,
) -> list[AppInfo]:
    """Clean, deduplicate, and rank discovered macOS applications."""
    by_name: dict[str, AppInfo] = {}
    default_name = _app_name(default_app) if default_app else None

    def register(app_path: str, *, is_default: bool = False, force: bool = False) -> None:
        if not app_path:
            return
        if not force and not _is_clean_app_path(app_path, home=home):
            return
        name = _app_name(app_path)
        if name in EXCLUDED_APP_NAMES:
            return
        existing = by_name.get(name)
        if existing is None or (is_default and not existing.is_default):
            by_name[name] = AppInfo(name=name, path=app_path, is_default=is_default)

    if default_app:
        register(default_app, is_default=True, force=True)
    for app_path in raw_apps:
        is_def = bool(default_app and app_path == default_app)
        register(app_path, is_default=is_def)
    for app_path in extra_apps:
        is_def = bool(default_name and _app_name(app_path) == default_name)
        register(app_path, is_default=is_def)

    preferred_index = {name: i for i, name in enumerate(PREFERRED_APP_ORDER)}

    def sort_key(app: AppInfo) -> tuple[int, int, str]:
        if app.is_default:
            return (0, 0, app.name.lower())
        if app.name in preferred_index:
            return (1, preferred_index[app.name], app.name.lower())
        return (2, 0, app.name.lower())

    return sorted(by_name.values(), key=sort_key)


def discover_apps(
    path: Path,
    *,
    is_dir: bool | None = None,
    is_binary_file: bool | None = None,
    platform: str = sys.platform,
) -> list[AppInfo]:
    """Discover macOS apps that can open PATH, ranked with common apps first."""
    if platform != "darwin":
        return []
    is_dir = path.is_dir() if is_dir is None else is_dir
    if is_dir:
        extra_names = DIR_EXTRA_APPS
    else:
        binary = is_binary(path) if is_binary_file is None else is_binary_file
        if path.suffix.lower() in MARKDOWN_SUFFIXES:
            extra_names = MARKDOWN_EXTRA_APPS
        elif not binary:
            extra_names = TEXT_EXTRA_APPS
        else:
            extra_names = ()

    raw_apps: list[str] = []
    default_app: str | None = None
    try:
        done = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e", _JXA_LIST_APPS, str(path)],
            capture_output=True,
            text=True,
            timeout=3,
            check=True,
        )
        data = json.loads(done.stdout)
        raw_apps = list(data.get("apps") or [])
        default_app = data.get("default")
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        pass

    return filter_and_rank_apps(
        raw_apps,
        default_app,
        extra_apps=installed_app_paths(extra_names),
    )


def _app_icon(app: AppInfo) -> str:
    if app.is_default:
        return "star"
    if app.name in EDITOR_APP_NAMES:
        return "code"
    if app.name in BROWSER_APP_NAMES:
        return "globe"
    if app.name in TERMINAL_APP_NAMES:
        return "terminal"
    return "document"


def relative_display_path(path: Path, root: Path) -> str:
    """PATH relative to ROOT, or PATH itself if it is not below ROOT.

    The tree lists a folder reached through a symlink by its real path.
    """
    for base in (root, root.resolve()):
        if path.is_relative_to(base):
            return str(path.relative_to(base))
    return str(path)


def build_menu_items(
    path: Path,
    root: Path,
    *,
    apps: Sequence[AppInfo],
    is_dir: bool,
    is_binary_file: bool,
    platform: str = sys.platform,
) -> list[dict[str, str]]:
    """Build Rex picker items (`rex.ui.pick`) for a file or directory."""
    items: list[dict[str, str]] = []
    rel = relative_display_path(path, root)

    if is_dir:
        if platform == "darwin":
            items.append(
                {
                    "id": "open_finder",
                    "title": "Open in Finder",
                    "subtitle": "Finder",
                    "icon": "folder",
                }
            )
        else:
            items.append(
                {
                    "id": "open_default",
                    "title": "Open with default app",
                    "subtitle": str(path),
                    "icon": "folder",
                }
            )
    else:
        if platform == "darwin":
            items.append(
                {
                    "id": "quicklook",
                    "title": "Quick Look",
                    "subtitle": "Native macOS preview (Esc to close)",
                    "icon": "document",
                }
            )
            items.append(
                {
                    "id": "reveal",
                    "title": "Reveal in Finder",
                    "subtitle": "Finder",
                    "icon": "folder",
                }
            )
        else:
            items.append(
                {
                    "id": "open_default",
                    "title": "Open with default app",
                    "subtitle": "rex open",
                    "icon": "star",
                }
            )

    for app in apps:
        item: dict[str, str] = {
            "id": f"app:{app.path}",
            "title": f"Open with {app.name}",
            "subtitle": app.path,
            "icon": _app_icon(app),
        }
        if app.is_default:
            item["detail"] = "Default"
        items.append(item)

    if not is_dir and not is_binary_file:
        items.append(
            {
                "id": "preview_terminal",
                "title": "Terminal split preview",
                "subtitle": "View in a right split with bat / glow",
                "icon": "terminal",
            }
        )

    items.append(
        {
            "id": "insert_path",
            "title": "Insert path into shell",
            "subtitle": rel,
            "icon": "terminal",
        }
    )
    items.append(
        {
            "id": "copy_rel",
            "title": "Copy relative path",
            "subtitle": rel,
            "icon": "link",
        }
    )
    items.append(
        {
            "id": "copy_abs",
            "title": "Copy absolute path",
            "subtitle": str(path),
            "icon": "link",
        }
    )
    return items


def copy_to_clipboard(
    text: str,
    *,
    platform: str = sys.platform,
    on_osc52: Callable[[str], None] | None = None,
    env: Mapping[str, str] | None = None,
) -> bool:
    """Copy TEXT to the system or Rex client clipboard.

    On macOS uses `pbcopy` (falling back to OSC 52 if unavailable). On Linux and
    other non-macOS systems, emits OSC 52 via `on_osc52` so remote Rex clients
    receive the copy even on headless servers, and also updates the local Wayland
    or X11 clipboard when a display session is active.
    """
    env = os.environ if env is None else env
    copied = False
    candidates: list[list[str]] = []
    if platform == "darwin":
        candidates.append(["pbcopy"])
    else:
        if on_osc52 is not None:
            on_osc52(text)
            copied = True
        if env.get("WAYLAND_DISPLAY"):
            candidates.append(["wl-copy"])
        if env.get("DISPLAY"):
            candidates.extend(
                [
                    ["xclip", "-selection", "clipboard"],
                    ["xsel", "--clipboard", "--input"],
                ]
            )
    for cmd in candidates:
        if shutil.which(cmd[0]):
            try:
                subprocess.run(
                    cmd,
                    input=text,
                    text=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                    timeout=3,
                )
                return True
            except (OSError, subprocess.SubprocessError):
                continue
    if not copied and on_osc52 is not None:
        on_osc52(text)
        return True
    return copied


def _spawn_detached(command: Sequence[str]) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        list(command),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def execute_action(
    action_id: str,
    path: Path,
    root: Path,
    anchor: str,
    *,
    on_terminal_preview: Callable[[Path], None] | None = None,
    on_quicklook: Callable[[Path], None] | None = None,
    on_osc52: Callable[[str], None] | None = None,
    platform: str = sys.platform,
) -> None:
    """Run the action chosen from the context menu."""
    if action_id == "quicklook":
        if on_quicklook is not None:
            on_quicklook(path)
        else:
            open_quicklook(path)
        return
    if action_id == "preview_terminal":
        if on_terminal_preview is not None:
            on_terminal_preview(path)
        return
    if action_id == "reveal" and platform == "darwin":
        _spawn_detached(["open", "-R", str(path)])
        return
    if action_id == "open_finder" and platform == "darwin":
        _spawn_detached(["open", "-a", "Finder", str(path)])
        return
    if action_id == "open_default":
        if platform == "darwin":
            _spawn_detached(["open", str(path)])
        else:
            _spawn_detached(["rex", "open", str(path)])
        return
    if action_id.startswith("app:"):
        app_path = action_id[4:]
        if platform == "darwin":
            _spawn_detached(["open", "-a", app_path, str(path)])
        else:
            _spawn_detached(["rex", "open", str(path)])
        return
    if action_id == "insert_path":
        shown = relative_display_path(path, root)
        rex.run("send", "-b", anchor, shlex.quote(shown) + " ", check=False)
        return
    if action_id == "copy_rel":
        text = relative_display_path(path, root)
        if on_osc52 is not None:
            copy_to_clipboard(text, platform=platform, on_osc52=on_osc52)
        else:
            copy_to_clipboard(text, platform=platform)
        return
    if action_id == "copy_abs":
        text = str(path)
        if on_osc52 is not None:
            copy_to_clipboard(text, platform=platform, on_osc52=on_osc52)
        else:
            copy_to_clipboard(text, platform=platform)
        return
