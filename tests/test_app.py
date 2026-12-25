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


def test_single_click_expands_and_collapses_folders(tmp_path):
    empty = tmp_path / "aaa_empty"
    empty.mkdir()
    skills = tmp_path / "skills"
    skills.mkdir()
    (skills / "bug-triage").mkdir()

    class Harness(App[None]):
        def compose(self) -> ComposeResult:
            yield FileDirectoryTree(tmp_path)

    async def run() -> None:
        app = Harness()
        async with app.run_test(size=(30, 20)) as pilot:
            await pilot.pause(0.2)
            tree = app.query_one(FileDirectoryTree)
            tree.DOUBLE_CLICK_SECONDS = 0.08
            empty_node = tree.get_node_at_line(1)
            skills_node = tree.get_node_at_line(2)
            assert empty_node is not None and not empty_node.is_expanded
            assert skills_node is not None and not skills_node.is_expanded

            # Single click on unloaded non-empty folder name expands it.
            await pilot.click(FileDirectoryTree, offset=(8, 2), button=1)
            await pilot.pause(0.15)
            assert skills_node.is_expanded
            assert tree.cursor_line == 2

            # Single click again on expanded folder name collapses it.
            await pilot.click(FileDirectoryTree, offset=(8, 2), button=1)
            await pilot.pause(0.15)
            assert not skills_node.is_expanded

            # Single click on already-loaded collapsed folder icon re-expands it.
            await pilot.click(FileDirectoryTree, offset=(5, 2), button=1)
            await pilot.pause(0.15)
            assert skills_node.is_expanded

            # Single click on expanded folder icon collapses it.
            await pilot.click(FileDirectoryTree, offset=(5, 2), button=1)
            await pilot.pause(0.15)
            assert not skills_node.is_expanded

            # Single click on empty folder expands, then collapses.
            await pilot.click(FileDirectoryTree, offset=(8, 1), button=1)
            await pilot.pause(0.15)
            assert empty_node.is_expanded
            await pilot.click(FileDirectoryTree, offset=(8, 1), button=1)
            await pilot.pause(0.15)
            assert not empty_node.is_expanded

    asyncio.run(run())


def test_double_click_expands_and_collapses_folder_without_bouncing(tmp_path):
    folder_a = tmp_path / "aaa_folder"
    folder_a.mkdir()
    (folder_a / "child.txt").write_text("a\n")
    folder_b = tmp_path / "bbb_folder"
    folder_b.mkdir()
    (folder_b / "child.txt").write_text("b\n")

    class Harness(App[None]):
        def compose(self) -> ComposeResult:
            yield FileDirectoryTree(tmp_path)

    async def run() -> None:
        app = Harness()
        async with app.run_test(size=(30, 20)) as pilot:
            await pilot.pause(0.2)
            tree = app.query_one(FileDirectoryTree)
            node_a = tree.get_node_at_line(1)
            node_b = tree.get_node_at_line(2)
            assert node_a is not None and not node_a.is_expanded
            assert node_b is not None and not node_b.is_expanded

            # Double-click collapsed unloaded folder expands it and stays expanded.
            await pilot.click(FileDirectoryTree, offset=(8, 1), button=1, times=2)
            await pilot.pause(0.15)
            assert node_a.is_expanded

            # Double-click expanded folder (with slight drift) collapses and stays collapsed.
            await pilot.click(FileDirectoryTree, offset=(8, 1), button=1)
            await pilot.pause(0.05)
            await pilot.click(FileDirectoryTree, offset=(9, 1), button=1)
            await pilot.pause(0.15)
            assert not node_a.is_expanded

            # Double-click already-loaded collapsed folder expands it and stays expanded.
            await pilot.click(FileDirectoryTree, offset=(8, 1), button=1, times=2)
            await pilot.pause(0.15)
            assert node_a.is_expanded

            # Double-click expanded folder with identical pointer position collapses it.
            await pilot.click(FileDirectoryTree, offset=(8, 1), button=1, times=2)
            await pilot.pause(0.15)
            assert not node_a.is_expanded

            # Rapid clicks on two DIFFERENT folders toggle both immediately.
            await pilot.click(FileDirectoryTree, offset=(8, 1), button=1)
            await pilot.pause(0.05)
            # After aaa_folder expands with 1 child, bbb_folder moves to line 3.
            await pilot.click(FileDirectoryTree, offset=(8, 3), button=1)
            await pilot.pause(0.15)
            assert node_a.is_expanded
            assert node_b.is_expanded

    asyncio.run(run())


def test_double_click_collapsing_scrolled_folder_does_not_click_shifted_neighbor(tmp_path):
    for i in range(12):
        d = tmp_path / f"dir_{i:02d}"
        d.mkdir()
        (d / "item.txt").write_text("x\n")
    target = tmp_path / "z_target"
    target.mkdir()
    for i in range(12):
        (target / f"sub_{i:02d}").mkdir()

    class Harness(App[None]):
        def compose(self) -> ComposeResult:
            yield FileDirectoryTree(tmp_path)

    async def run() -> None:
        app = Harness()
        async with app.run_test(size=(30, 10)) as pilot:
            await pilot.pause(0.2)
            tree = app.query_one(FileDirectoryTree)
            # Expand z_target (line 13) and scroll so z_target sits near top of viewport.
            target_node = tree.get_node_at_line(13)
            assert target_node is not None
            target_node.expand()
            await pilot.pause(0.2)
            assert target_node.is_expanded

            tree.scroll_to(0, 12, animate=False)
            await pilot.pause(0.1)
            # At scroll_y=12, line 13 (z_target) is at viewport y=1.
            await pilot.click(FileDirectoryTree, offset=(8, 1), button=1, times=2)
            await pilot.pause(0.15)
            assert not target_node.is_expanded
            # None of the upper sibling folders that scrolled under y=1 should have expanded.
            for i in range(12):
                sibling = tree.get_node_at_line(i + 1)
                assert sibling is not None and not sibling.is_expanded

    asyncio.run(run())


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
