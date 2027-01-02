import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from rex_files import actions
from rex_files.actions import (
    ActionContext,
    ActionError,
    AppInfo,
    build_menu_items,
    execute_action,
    filter_and_rank_apps,
    relative_display_path,
    smart_open_command,
)


def test_filter_and_rank_apps_cleans_and_prioritizes():
    raw = [
        "/Applications/Xcode.app/Contents/Applications/Instruments.app",
        "/Users/me/Library/Application Support/Updater/Helper.app",
        "/System/Library/CoreServices/Finder.app",
        "/Applications/QLMarkdown.app",
        "/Applications/Notes.app",
        "/Applications/Warp.app",
        "/Applications/Zed.app",
        "/Applications/Typora.app",
    ]
    ranked = filter_and_rank_apps(
        raw,
        default_app="/Applications/Typora.app",
        extra_apps=["/Applications/Zed.app"],
        home=Path("/Users/me"),
    )
    names = [a.name for a in ranked]
    assert names == ["Typora", "Zed", "Warp", "Notes"]
    assert ranked[0].is_default is True
    assert all(not a.is_default for a in ranked[1:])


def test_safari_is_offered_from_where_macos_keeps_it():
    safari = "/System/Volumes/Preboot/Cryptexes/App/System/Applications/Safari.app"
    chrome = "/Applications/Google Chrome.app"
    ranked = filter_and_rank_apps([safari, chrome], default_app=chrome)
    assert [(app.name, app.path) for app in ranked][1:] == [("Safari", safari)]


def test_build_menu_items_for_file_on_macos():
    root = Path("/repo")
    file_path = root / "docs" / "README.md"
    apps = [
        AppInfo("Typora", "/Applications/Typora.app", is_default=True),
        AppInfo("Zed", "/Applications/Zed.app"),
    ]
    items = build_menu_items(
        file_path, root, apps=apps, is_dir=False, is_binary_file=False, platform="darwin"
    )
    ids = [i["id"] for i in items]
    assert ids[:4] == [
        "quicklook",
        "reveal",
        "app:/Applications/Typora.app",
        "app:/Applications/Zed.app",
    ]
    assert "preview_terminal" in ids
    assert ids[-3:] == ["insert_path", "copy_rel", "copy_abs"]
    typora_item = next(i for i in items if i["id"] == "app:/Applications/Typora.app")
    assert typora_item["detail"] == "Default"


def test_build_menu_items_for_directory_on_macos():
    root = Path("/repo")
    dir_path = root / "src"
    apps = [AppInfo("Zed", "/Applications/Zed.app")]
    items = build_menu_items(
        dir_path, root, apps=apps, is_dir=True, is_binary_file=False, platform="darwin"
    )
    ids = [i["id"] for i in items]
    assert ids[0] == "open_finder"
    assert "quicklook" not in ids
    assert "preview_terminal" not in ids
    assert "app:/Applications/Zed.app" in ids


def test_smart_open_command_uses_typora_for_md_and_zed_for_code(tmp_path):
    md = tmp_path / "README.md"
    md.write_text("# hi\n")
    py = tmp_path / "app.py"
    py.write_text("print(1)\n")
    png = tmp_path / "img.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n\0\0")

    installed = {
        "Typora": "/Applications/Typora.app",
        "Zed": "/Applications/Zed.app",
        "Cursor": "/Applications/Cursor.app",
    }
    resolve = installed.get

    assert smart_open_command(md, platform="darwin", resolve_app=resolve) == [
        "open",
        "-a",
        "/Applications/Typora.app",
        str(md),
    ]
    assert smart_open_command(py, platform="darwin", resolve_app=resolve) == [
        "open",
        "-a",
        "/Applications/Zed.app",
        str(py),
    ]
    assert smart_open_command(png, platform="darwin", resolve_app=resolve) == ["open", str(png)]
    assert smart_open_command(py, platform="darwin", code_app="Cursor", resolve_app=resolve) == [
        "open",
        "-a",
        "/Applications/Cursor.app",
        str(py),
    ]
    assert smart_open_command(py, platform="darwin", code_app="", resolve_app=resolve) == [
        "open",
        str(py),
    ]
    assert smart_open_command(py, platform="darwin", resolve_app=lambda _: None) == [
        "open",
        str(py),
    ]
    assert smart_open_command(md, platform="linux", resolve_app=resolve) == ["rex", "open", str(md)]


def test_copy_to_clipboard_uses_osc52_on_headless_linux(monkeypatch):
    osc52: list[str] = []
    ran: list[list[str]] = []
    monkeypatch.setattr(actions.shutil, "which", lambda cmd: f"/usr/bin/{cmd}")
    monkeypatch.setattr(
        actions.subprocess,
        "run",
        lambda cmd, **kw: ran.append(list(cmd)),
    )

    ok = actions.copy_to_clipboard("docs/a.md", platform="linux", on_osc52=osc52.append, env={})
    assert ok is True
    assert osc52 == ["docs/a.md"]
    assert ran == []


def test_copy_to_clipboard_falls_through_failed_linux_tools_with_devnull(monkeypatch):
    calls: list[tuple[list[str], int | None, int | None]] = []

    def fake_run(cmd, **kw):
        calls.append((list(cmd), kw.get("stdout"), kw.get("stderr")))
        if cmd[0] == "wl-copy":
            raise actions.subprocess.CalledProcessError(1, cmd)
        return MagicMock()

    monkeypatch.setattr(actions.shutil, "which", lambda cmd: f"/usr/bin/{cmd}")
    monkeypatch.setattr(actions.subprocess, "run", fake_run)

    ok = actions.copy_to_clipboard(
        "hello",
        platform="linux",
        env={"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"},
    )
    assert ok is True
    assert [c[0][0] for c in calls] == ["wl-copy", "xclip"]
    assert all(
        stdout == actions.subprocess.DEVNULL and stderr == actions.subprocess.DEVNULL
        for _, stdout, stderr in calls
    )


def test_relative_path_below_a_symlinked_root(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    # The tree shows the root as `link` but lists what is in it by its real path.
    assert relative_display_path(real.resolve() / "a.txt", link) == "a.txt"
    assert relative_display_path(link / "a.txt", link) == "a.txt"
    assert relative_display_path(Path("/elsewhere/a.txt"), link) == "/elsewhere/a.txt"


@pytest.fixture
def spawned(monkeypatch):
    commands: list[list[str]] = []
    monkeypatch.setattr(actions, "_spawn_detached", lambda command: commands.append(list(command)))
    return commands


@pytest.fixture
def copied(monkeypatch):
    texts: list[str] = []
    monkeypatch.setattr(
        actions, "copy_to_clipboard", lambda text, **_options: texts.append(text) or True
    )
    return texts


@pytest.fixture
def sent(monkeypatch):
    commands: list[tuple[str, ...]] = []
    monkeypatch.setattr(actions.rex, "run", lambda *args, **_options: commands.append(args) or "")
    return commands


def context(path: str = "/repo/docs/a b.md", **options) -> ActionContext:
    return ActionContext(Path(path), Path("/repo"), "blk1", **{"platform": "darwin", **options})


@pytest.mark.parametrize(
    ("action", "platform", "command"),
    [
        ("reveal", "darwin", ["open", "-R"]),
        ("open_finder", "darwin", ["open", "-a", "Finder"]),
        ("app:/Applications/Zed.app", "darwin", ["open", "-a", "/Applications/Zed.app"]),
        ("open_default", "linux", ["rex", "open"]),
    ],
)
def test_actions_that_open_something(spawned, action, platform, command):
    execute_action(action, context(platform=platform))
    assert spawned == [[*command, "/repo/docs/a b.md"]]


def test_spawn_detached_reports_failure(monkeypatch):
    captured: dict[str, object] = {}
    proc = MagicMock(returncode=1)
    proc.communicate.return_value = (None, "remote control is disabled\n")

    def fake_popen(cmd, **kw):
        captured.update(kw)
        return proc

    monkeypatch.setattr(actions.subprocess, "Popen", fake_popen)
    with pytest.raises(ActionError, match="remote control is disabled"):
        actions._spawn_detached(["rex", "open", "/repo/a.txt"])
    assert captured.get("errors") == "replace"


def test_spawn_detached_falls_back_when_stderr_is_empty(monkeypatch):
    proc = MagicMock(returncode=1)
    proc.communicate.return_value = (None, "")
    monkeypatch.setattr(actions.subprocess, "Popen", lambda *_args, **_kw: proc)
    with pytest.raises(ActionError, match="open failed"):
        actions._spawn_detached(["open", "/repo/a.txt"])


def test_spawn_detached_leaves_slow_command_running_on_timeout(monkeypatch):
    proc = MagicMock(returncode=None)
    proc.communicate.side_effect = actions.subprocess.TimeoutExpired(["rex", "open"], 10)
    monkeypatch.setattr(actions.subprocess, "Popen", lambda *_args, **_kw: proc)
    actions._spawn_detached(["rex", "open", "/repo/big.bin"])
    proc.kill.assert_not_called()
    proc.terminate.assert_not_called()


def test_actions_that_the_app_carries_out():
    quicklook, terminal = MagicMock(), MagicMock()
    execute_action("quicklook", context(on_quicklook=quicklook))
    execute_action("preview_terminal", context(on_terminal_preview=terminal))
    quicklook.assert_called_once_with(Path("/repo/docs/a b.md"))
    terminal.assert_called_once_with(Path("/repo/docs/a b.md"))


def test_copy_actions(copied):
    execute_action("copy_rel", context())
    execute_action("copy_abs", context())
    assert copied == ["docs/a b.md", "/repo/docs/a b.md"]


def test_copy_reaches_the_terminal_over_osc52(monkeypatch):
    osc52: list[str] = []
    monkeypatch.setattr(actions.shutil, "which", lambda _cmd: None)
    execute_action("copy_rel", context(platform="linux", on_osc52=osc52.append))
    assert osc52 == ["docs/a b.md"]


def test_copy_that_fails_says_so(monkeypatch):
    monkeypatch.setattr(actions.shutil, "which", lambda _cmd: None)
    with pytest.raises(ActionError, match="could not copy"):
        execute_action("copy_rel", context())


@pytest.mark.parametrize(
    ("path", "typed"),
    [("/repo/docs/a b.md", "'docs/a b.md' "), ("/repo/-rf", "./-rf "), ("/etc/x", "/etc/x ")],
)
def test_insert_path_types_it_as_one_argument(sent, path, typed):
    execute_action("insert_path", context(path))
    assert sent == [("send", "-b", "blk1", "--", typed)]


@pytest.mark.parametrize("platform", ["darwin", "linux"])
@pytest.mark.parametrize(("is_dir", "is_binary"), [(True, False), (False, False), (False, True)])
def test_every_menu_item_can_be_run(spawned, copied, sent, platform, is_dir, is_binary):
    done = MagicMock()
    options = {"on_quicklook": done, "on_terminal_preview": done, "platform": platform}
    apps = [AppInfo("Zed", "/Applications/Zed.app")] if platform == "darwin" else []
    items = build_menu_items(
        Path("/repo/a"),
        Path("/repo"),
        apps=apps,
        is_dir=is_dir,
        is_binary_file=is_binary,
        platform=platform,
    )
    for item in items:
        execute_action(item["id"], context("/repo/a", **options))
    assert len(items) == len(spawned) + len(copied) + len(sent) + done.call_count


def test_menu_for_binary_files_and_on_linux():
    def ids(**kind) -> list[str]:
        items = build_menu_items(Path("/repo/a"), Path("/repo"), apps=[], **kind)
        return [item["id"] for item in items]

    rest = ["insert_path", "copy_rel", "copy_abs"]
    assert ids(is_dir=False, is_binary_file=True, platform="darwin") == [
        "quicklook",
        "reveal",
        *rest,
    ]
    assert ids(is_dir=False, is_binary_file=False, platform="linux") == [
        "open_default",
        "preview_terminal",
        *rest,
    ]
    assert ids(is_dir=True, is_binary_file=False, platform="linux") == rest


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS LaunchServices only")
def test_discover_apps_finds_real_apps_on_macos(tmp_path):
    f = tmp_path / "note.txt"
    f.write_text("hello\n")
    apps = actions.discover_apps(f)
    assert apps
    assert any(app.is_default for app in apps)
    assert all(Path(app.path).exists() for app in apps)


def test_menu_shows_paths_with_braces_as_they_are():
    items = build_menu_items(
        Path("/repo/{path}.txt"), Path("/repo"), apps=[], is_dir=False, is_binary_file=True
    )
    assert {i["id"]: i["subtitle"] for i in items}["copy_rel"] == "{path}.txt"


def test_unknown_action_is_an_error():
    with pytest.raises(ActionError, match="unknown action"):
        execute_action("nonsense", context())
