import asyncio
import json
from pathlib import Path

from textual.app import App, ComposeResult

from rex_files import rex
from rex_files.app import ActionMenuScreen, FileDirectoryTree, FileTree


def test_right_click_requests_context_menu_without_selecting(tmp_path):
    (tmp_path / "README.md").write_text("# hi\n")
    (tmp_path / "sub").mkdir()

    selected: list[Path] = []
    menus: list[Path] = []

    class Harness(App[None]):
        def compose(self) -> ComposeResult:
            yield FileDirectoryTree(tmp_path)

        def on_directory_tree_file_selected(self, event: FileDirectoryTree.FileSelected) -> None:
            selected.append(Path(event.path))

        def on_file_directory_tree_context_menu_requested(
            self, event: FileDirectoryTree.ContextMenuRequested
        ) -> None:
            menus.append(event.path)

    async def run() -> None:
        app = Harness()
        async with app.run_test() as pilot:
            await pilot.pause(0.2)
            # Line 0 is the root folder; line 1 is the first child (`sub` or `README.md`).
            await pilot.click(FileDirectoryTree, offset=(2, 1), button=3)
            await pilot.pause(0.1)

    asyncio.run(run())
    assert len(menus) == 1
    assert menus[0].parent == tmp_path
    assert selected == []


def test_fallback_action_menu_screen_returns_selected_id():
    results: list[str | None] = []
    items = [
        {"id": "reveal", "title": "Reveal in Finder"},
        {"id": "app:/Applications/Zed.app", "title": "Open with Zed"},
    ]

    class Harness(App[None]):
        def on_mount(self) -> None:
            self.push_screen(ActionMenuScreen("README.md", items), results.append)

    async def run() -> None:
        app = Harness()
        async with app.run_test() as pilot:
            await pilot.pause(0.1)
            await pilot.press("down", "enter")
            await pilot.pause(0.1)

    asyncio.run(run())
    assert results == ["app:/Applications/Zed.app"]


def test_space_quick_opens_file_and_toggles_folder(tmp_path):
    (tmp_path / "README.md").write_text("# hi\n")
    sub = tmp_path / "aaa_folder"
    sub.mkdir()
    (sub / "inside.txt").write_text("x\n")

    quick_opened: list[Path] = []

    class Harness(App[None]):
        def compose(self) -> ComposeResult:
            yield FileDirectoryTree(tmp_path)

        def on_file_directory_tree_quick_open_requested(
            self, event: FileDirectoryTree.QuickOpenRequested
        ) -> None:
            quick_opened.append(event.path)

    async def run() -> None:
        app = Harness()
        async with app.run_test() as pilot:
            await pilot.pause(0.2)
            tree = app.query_one(FileDirectoryTree)
            tree.focus()
            # Folders are listed first (`aaa_folder` at line 1), then `README.md` at line 2.
            tree.cursor_line = 1
            folder_node = tree.get_node_at_line(1)
            assert folder_node is not None and not folder_node.is_expanded
            await pilot.press("space")
            await pilot.pause(0.1)
            assert folder_node.is_expanded
            assert quick_opened == []

            # Collapse folder back, then press Space on README.md.
            await pilot.press("space")
            await pilot.pause(0.1)
            tree.cursor_line = 2
            await pilot.press("space")
            await pilot.pause(0.1)

    asyncio.run(run())
    assert quick_opened == [tmp_path / "README.md"]


def test_single_click_selects_and_double_click_opens_file(tmp_path):
    (tmp_path / "README.md").write_text("# hi\n")
    (tmp_path / "aaa_folder").mkdir()

    selected: list[Path] = []
    quick_opened: list[Path] = []

    class Harness(App[None]):
        def compose(self) -> ComposeResult:
            yield FileDirectoryTree(tmp_path)

        def on_directory_tree_file_selected(self, event: FileDirectoryTree.FileSelected) -> None:
            selected.append(Path(event.path))

        def on_file_directory_tree_quick_open_requested(
            self, event: FileDirectoryTree.QuickOpenRequested
        ) -> None:
            quick_opened.append(event.path)

    async def run() -> None:
        app = Harness()
        async with app.run_test() as pilot:
            await pilot.pause(0.2)
            tree = app.query_one(FileDirectoryTree)

            # Single click on README.md (line 2) only moves cursor; does not open or preview.
            await pilot.click(FileDirectoryTree, offset=(3, 2), button=1)
            await pilot.pause(0.1)
            assert tree.cursor_line == 2
            assert selected == []
            assert quick_opened == []

            # Second click within the double-click window opens the file once.
            await pilot.click(FileDirectoryTree, offset=(4, 2), button=1)
            await pilot.pause(0.1)
            assert quick_opened == [tmp_path / "README.md"]

            # Immediate third click does not re-trigger open.
            await pilot.click(FileDirectoryTree, offset=(4, 2), button=1)
            await pilot.pause(0.1)
            assert quick_opened == [tmp_path / "README.md"]

    asyncio.run(run())
    assert selected == []


def test_follow_handles_process_changed_and_closes_preview_on_anchor_exit(monkeypatch, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    events_lines = [
        json.dumps(
            {
                "payload": {
                    "event": {
                        "type": "block_event",
                        "payload": {
                            "block_id": "blk-anchor",
                            "name": "process_changed",
                            "payload": {"foreground": {"pid": 42, "name": "bash", "cwd": str(sub)}},
                        },
                    }
                }
            }
        ).encode()
        + b"\n",
        json.dumps(
            {
                "payload": {
                    "event": {
                        "type": "block_closed",
                        "payload": {"block_id": "blk-anchor"},
                    }
                }
            }
        ).encode()
        + b"\n",
    ]

    class FakeProc:
        def __init__(self) -> None:
            self.returncode: int | None = None
            self.stdout = self._iter_lines()

        async def _iter_lines(self):
            for line in events_lines:
                await asyncio.sleep(0.05)
                yield line

        def terminate(self) -> None:
            self.returncode = 0

    async def fake_exec(*_args, **_kwargs):
        return FakeProc()

    closed_blocks: list[str] = []
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.setattr(rex, "close_block", closed_blocks.append)

    observed_paths: list[Path] = []

    async def run() -> None:
        app = FileTree("blk-anchor", "sess-1", None, "left", tmp_path)
        app.preview_block = "blk-preview"
        async with app.run_test() as pilot:
            await pilot.pause(0.08)
            observed_paths.append(Path(app.query_one(FileDirectoryTree).path))
            await pilot.pause(0.2)

    asyncio.run(run())
    assert observed_paths == [sub]
    assert closed_blocks == ["blk-preview"]
