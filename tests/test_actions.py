from pathlib import Path
from unittest.mock import MagicMock

from rex_files import actions
from rex_files.actions import (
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


def test_execute_action_dispatches_open_commands(monkeypatch):
    spawned: list[list[str]] = []
    monkeypatch.setattr(actions, "_spawn_detached", lambda cmd: spawned.append(list(cmd)))
    copied: list[str] = []
    monkeypatch.setattr(
        actions, "copy_to_clipboard", lambda text, platform="darwin": copied.append(text) or True
    )
    sent: list[tuple[str, ...]] = []
    monkeypatch.setattr(actions.rex, "run", lambda *args, **kw: sent.append(args) or "")

    root = Path("/repo")
    target = root / "docs" / "a b.md"
    ql_calls: list[Path] = []
    term_calls: list[Path] = []

    execute_action("reveal", target, root, "blk1", platform="darwin")
    execute_action("open_finder", root / "docs", root, "blk1", platform="darwin")
    execute_action("app:/Applications/Zed.app", target, root, "blk1", platform="darwin")
    execute_action("quicklook", target, root, "blk1", on_quicklook=ql_calls.append)
    execute_action("preview_terminal", target, root, "blk1", on_terminal_preview=term_calls.append)
    execute_action("copy_rel", target, root, "blk1", platform="darwin")
    execute_action("copy_abs", target, root, "blk1", platform="darwin")
    execute_action("insert_path", target, root, "blk1", platform="darwin")

    assert spawned == [
        ["open", "-R", str(target)],
        ["open", "-a", "Finder", str(root / "docs")],
        ["open", "-a", "/Applications/Zed.app", str(target)],
    ]
    assert ql_calls == [target]
    assert term_calls == [target]
    assert copied == ["docs/a b.md", str(target)]
    assert sent == [("send", "-b", "blk1", "'docs/a b.md' ")]


def test_execute_action_app_non_macos_falls_back_to_rex_open(monkeypatch):
    spawn = MagicMock()
    monkeypatch.setattr(actions, "_spawn_detached", spawn)
    execute_action("app:/usr/bin/zed", Path("/repo/a.md"), Path("/repo"), "blk1", platform="linux")
    spawn.assert_called_once_with(["rex", "open", "/repo/a.md"])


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


def test_execute_action_forwards_on_osc52(monkeypatch):
    osc52: list[str] = []
    monkeypatch.setattr(actions.shutil, "which", lambda _cmd: None)
    execute_action(
        "copy_rel",
        Path("/repo/docs/a.md"),
        Path("/repo"),
        "blk1",
        platform="linux",
        on_osc52=osc52.append,
    )
    assert osc52 == ["docs/a.md"]


def test_relative_path_below_a_symlinked_root(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    # The tree shows the root as `link` but lists what is in it by its real path.
    assert relative_display_path(real.resolve() / "a.txt", link) == "a.txt"
    assert relative_display_path(link / "a.txt", link) == "a.txt"
    assert relative_display_path(Path("/elsewhere/a.txt"), link) == "/elsewhere/a.txt"
