import asyncio
import json
import os
import shutil
from pathlib import Path

from textual.app import App, ComposeResult

from rex_files import rex
from rex_files.app import ActionMenuScreen, FileDirectoryTree, FileTree
from rex_files.follow import DirectoryTracker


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


def test_single_click_broken_symlink_and_fifo_only_selects(tmp_path):
    broken = tmp_path / "broken_link"
    broken.symlink_to(tmp_path / "does_not_exist")
    pipe = tmp_path / "fifo_pipe"
    os.mkfifo(pipe)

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
            # Line 1: broken_link, Line 2: fifo_pipe (sorted alphabetically)
            await pilot.click(FileDirectoryTree, offset=(3, 1), button=1)
            await pilot.pause(0.1)
            assert tree.cursor_line == 1
            await pilot.click(FileDirectoryTree, offset=(3, 2), button=1)
            await pilot.pause(0.1)
            assert tree.cursor_line == 2

    asyncio.run(run())
    assert selected == []
    assert quick_opened == []


def test_space_on_broken_symlink_requests_quick_open(tmp_path):
    broken = tmp_path / "broken_link"
    broken.symlink_to(tmp_path / "does_not_exist")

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
            tree.cursor_line = 1
            await pilot.press("space")
            await pilot.pause(0.1)

    asyncio.run(run())
    assert quick_opened == [broken]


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
        app = FileTree("blk-anchor", "sess-1", None, "left", DirectoryTracker(tmp_path))
        app.preview_block = "blk-preview"
        async with app.run_test() as pilot:
            await pilot.pause(0.08)
            observed_paths.append(Path(app.query_one(FileDirectoryTree).path))
            await pilot.pause(0.2)

    asyncio.run(run())
    assert observed_paths == [sub]
    assert closed_blocks == ["blk-preview"]


def shown(tree: FileDirectoryTree) -> list[str]:
    nodes = [tree.get_node_at_line(line) for line in range(1, tree.last_line + 1)]
    return [str(node.label) for node in nodes if node is not None]


def run_in_tree(root: Path, check) -> None:
    """Run CHECK(tree, pilot) on a tree of ROOT with its first folder expanded."""

    class Harness(App[None]):
        def compose(self) -> ComposeResult:
            yield FileDirectoryTree(root)

    async def run() -> None:
        async with Harness().run_test(size=(40, 20)) as pilot:
            await pilot.pause(0.1)
            tree = pilot.app.query_one(FileDirectoryTree)
            tree.get_node_at_line(1).expand()
            await pilot.pause(0.1)
            await check(tree, pilot)

    asyncio.run(run())


def make_project(root: Path) -> None:
    (root / "aaa").mkdir()
    (root / "aaa" / "inner.txt").touch()
    (root / "b.txt").touch()
    (root / "d.txt").touch()


def test_sync_adds_and_removes_entries_in_place(tmp_path):
    make_project(tmp_path)

    async def check(tree, _pilot):
        tree.cursor_line = 3
        assert tree.cursor_node.data.path.name == "b.txt"

        (tmp_path / "aaa" / "new.txt").touch()
        (tmp_path / "a_first.txt").touch()
        (tmp_path / "zzz").mkdir()
        (tmp_path / "d.txt").unlink()
        await tree.sync()

        # Folders come first, `aaa` stays open, and the cursor stays on b.txt.
        assert shown(tree) == ["aaa", "inner.txt", "new.txt", "zzz", "a_first.txt", "b.txt"]
        assert tree.cursor_node.data.path.name == "b.txt"
        assert tree.get_node_at_line(tree.cursor_line) is tree.cursor_node

    run_in_tree(tmp_path, check)


def test_sync_moves_the_cursor_off_a_deleted_file(tmp_path):
    make_project(tmp_path)

    async def check(tree, _pilot):
        tree.cursor_line = 3
        (tmp_path / "b.txt").unlink()
        await tree.sync()
        assert tree.cursor_node.data.path.name == "d.txt"

        (tmp_path / "d.txt").unlink()
        await tree.sync()
        assert tree.cursor_node.data.path.name == "aaa"

        tree.cursor_line = 2
        (tmp_path / "aaa" / "inner.txt").unlink()
        await tree.sync()
        assert tree.cursor_node.data.path.name == "aaa"
        assert shown(tree) == ["aaa"]

    run_in_tree(tmp_path, check)


def test_sync_lists_only_folders_that_changed(tmp_path, monkeypatch):
    make_project(tmp_path)

    async def check(tree, _pilot):
        await tree.sync()
        listed = []
        monkeypatch.setattr(tree, "filter_paths", lambda paths: listed.append(1) or list(paths))
        await tree.sync()
        assert listed == []
        (tmp_path / "aaa" / "new.txt").touch()
        await tree.sync()
        assert listed == [1]
        await tree.sync(force=True)
        assert listed == [1, 1, 1]

    run_in_tree(tmp_path, check)


def test_sync_replaces_a_file_that_became_a_folder(tmp_path):
    make_project(tmp_path)

    async def check(tree, _pilot):
        (tmp_path / "b.txt").unlink()
        (tmp_path / "b.txt").mkdir()
        await tree.sync()
        assert shown(tree) == ["aaa", "inner.txt", "b.txt", "d.txt"]
        assert tree.get_node_at_line(3).allow_expand

    run_in_tree(tmp_path, check)


def test_tree_survives_its_root_being_deleted(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    make_project(root)

    async def check(tree, _pilot):
        shutil.rmtree(root)
        await tree.sync(force=True)
        assert tree.root.data.path == root

    run_in_tree(root, check)


def test_tree_syncs_by_itself(tmp_path, monkeypatch):
    make_project(tmp_path)
    monkeypatch.setattr(FileDirectoryTree, "SYNC_SECONDS", 0.05)

    async def check(tree, pilot):
        (tmp_path / "new.txt").touch()
        await pilot.pause(0.3)
        assert "new.txt" in shown(tree)

    run_in_tree(tmp_path, check)


def test_insert_path_reports_a_failure_instead_of_crashing(tmp_path, monkeypatch):
    (tmp_path / "-rf").touch()
    sent = []

    def fake_run(*args, **_options):
        if args[0] == "send":
            sent.append(args)
            raise rex.RexError("no such block")
        return ""

    monkeypatch.setattr(rex, "run", fake_run)
    monkeypatch.setattr(FileTree, "follow", lambda self: None)

    async def run() -> list[str]:
        app = FileTree("blk-anchor", "sess-1", None, "left", DirectoryTracker(tmp_path))
        async with app.run_test() as pilot:
            await pilot.pause(0.1)
            app.query_one(FileDirectoryTree).cursor_line = 1
            await pilot.press("i")
            await pilot.pause(0.1)
            return [note.message for note in app._notifications]

    assert asyncio.run(run()) == ["no such block"]
    assert sent == [("send", "-b", "blk-anchor", "--", "./-rf ")]
