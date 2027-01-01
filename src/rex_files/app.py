"""The file tree itself: a Textual app that runs inside the tree pane."""

from __future__ import annotations

import asyncio
import json
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import NamedTuple

from textual import events, work
from textual.app import App, ComposeResult
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import DirectoryTree, OptionList
from textual.widgets.directory_tree import DirEntry
from textual.widgets.option_list import Option
from textual.widgets.tree import TreeNode, UnknownNodeID

from rex_files import rex
from rex_files.actions import (
    ActionContext,
    ActionError,
    build_menu_items,
    discover_apps,
    execute_action,
    insert_path,
    open_smart_default,
)
from rex_files.follow import DirectoryTracker, is_dir, track
from rex_files.preview import is_binary, open_quicklook, preview_command


class FolderListing(NamedTuple):
    """What is in an open folder of the tree: each path, and whether it is a folder."""

    node: TreeNode[DirEntry]
    entry: DirEntry
    content: list[tuple[Path, bool]]


class FileDirectoryTree(DirectoryTree):
    """DirectoryTree with single-click select, double-click/Space open, and right-click menu."""

    DOUBLE_CLICK_SECONDS = 0.45
    # How often to look for files that were added to or removed from open folders.
    SYNC_SECONDS = 1.5

    class ContextMenuRequested(Message):
        """Posted when the user right-clicks a file or directory."""

        def __init__(self, path: Path) -> None:
            super().__init__()
            self.path = path

    class QuickOpenRequested(Message):
        """Posted when the user double-clicks or presses Space on a file."""

        def __init__(self, path: Path) -> None:
            super().__init__()
            self.path = path

    def __init__(self, path: str | Path, *args, **kwargs) -> None:
        super().__init__(path, *args, **kwargs)
        self._last_file_click: tuple[Path, float] | None = None
        self._last_folder_toggle: tuple[Path, float, tuple[int, int]] | None = None
        self._folder_times: dict[Path, int] = {}  # mtimes of the open folders, as last shown

    def on_mount(self) -> None:
        self._keep_in_sync()

    @work(exclusive=True, group="sync")
    async def _keep_in_sync(self) -> None:
        while True:
            await asyncio.sleep(self.SYNC_SECONDS)
            await self.sync()

    async def sync(self, *, force: bool = False) -> None:
        """Show files and folders that appeared on disk, and drop those that are gone.

        Nodes are added and removed in place: `DirectoryTree.reload` would lose
        the cursor and redraw everything. Adding, removing, or renaming an entry
        changes the mtime of its folder, so an unchanged folder costs one stat;
        FORCE lists every open folder regardless.
        """
        async with self.lock:  # the loader and clicks change nodes under it too
            folders = [(node, node.data) for node in self._open_folders() if node.data]
            seen = {} if force else self._folder_times
            changed, self._folder_times = await asyncio.to_thread(self._scan, folders, seen)
            for listing in changed:
                # The tree may have moved to another root while we were reading.
                if listing.node.data is listing.entry and self._has_node(listing.node):
                    self._update_folder(listing.node, listing.content)

    def _open_folders(self) -> Iterator[TreeNode[DirEntry]]:
        """The expanded folders whose content is on screen."""
        pending = [self.root]
        while pending:
            node = pending.pop()
            if node.is_expanded and node.data is not None and node.data.loaded:
                yield node
                pending.extend(child for child in node.children if child.allow_expand)

    def _has_node(self, node: TreeNode[DirEntry]) -> bool:
        try:
            return self.get_node_by_id(node.id) is node
        except UnknownNodeID:
            return False

    def _scan(
        self, folders: list[tuple[TreeNode[DirEntry], DirEntry]], seen: dict[Path, int]
    ) -> tuple[list[FolderListing], dict[Path, int]]:
        """List the FOLDERS whose mtime differs from SEEN; also return all their mtimes."""
        changed: list[FolderListing] = []
        times: dict[Path, int] = {}
        for node, entry in folders:
            try:
                # Read the time first: a change during the listing shows up next time.
                folder = entry.path.expanduser().resolve()
                times[entry.path] = folder.stat().st_mtime_ns
                if times[entry.path] != seen.get(entry.path):
                    content = [(p, is_dir(p)) for p in self.filter_paths(folder.iterdir())]
                    # The order DirectoryTree uses: folders first, then by name.
                    content.sort(key=lambda item: (not item[1], item[0].name.lower()))
                    changed.append(FolderListing(node, entry, content))
            except OSError:
                continue  # deleted or unreadable: its parent's listing decides
        return changed, times

    def _update_folder(self, folder: TreeNode[DirEntry], content: list[tuple[Path, bool]]) -> None:
        """Make the children of FOLDER match CONTENT, keeping those that still exist."""
        kinds = {path.name: is_folder for path, is_folder in content}
        cursor, cursor_index = self.cursor_node, None
        kept: set[str] = set()
        for index, child in enumerate(list(folder.children)):
            name = child.data.path.name if child.data else ""
            if kinds.get(name) is child.allow_expand:
                kept.add(name)
                continue
            child.remove()
            if cursor is not None and not self._has_node(cursor):
                cursor, cursor_index = None, index
        for index, (path, is_folder) in enumerate(content):
            if path.name not in kept:
                folder.add(path.name, DirEntry(path), before=index, allow_expand=is_folder)
        if cursor_index is not None:  # what the cursor was on is gone: go to its neighbor
            siblings = folder.children
            target = siblings[min(cursor_index, len(siblings) - 1)] if siblings else folder
            # Go by way of the root: the target often takes over the line of the
            # removed node, and setting the same line again would change nothing.
            self.cursor_line = 0
            self.cursor_line = target.line

    def action_toggle_node(self) -> None:
        """Expand/collapse folders on Space; open files with the smart default app."""
        self._last_folder_toggle = None
        node = self.cursor_node
        if node is not None and node.data is not None:
            path = Path(node.data.path)
            if path.is_file():
                self.post_message(self.QuickOpenRequested(path))
                return
        super().action_toggle_node()

    def _node_for_mouse_event(
        self, event: events.MouseEvent
    ) -> tuple[int | None, TreeNode[DirEntry] | None, Path | None]:
        line = event.style.meta.get("line")
        if not isinstance(line, int):
            line = event.y + int(self.scroll_y)
        node = self.get_node_at_line(line)
        if node is None or node.data is None:
            return None, None, None
        return line, node, Path(node.data.path)

    async def _on_mouse_down(self, event: events.MouseDown) -> None:
        if event.button == 3:
            event.stop()
            event.prevent_default()
            self._last_file_click = None
            self._last_folder_toggle = None
            line, _node, path = self._node_for_mouse_event(event)
            if line is not None and path is not None:
                self.cursor_line = line
                self.post_message(self.ContextMenuRequested(path))
            return
        # Textual dispatches `_on_mouse_down` along the MRO automatically;
        # calling `super()._on_mouse_down(event)` here would run it twice.

    async def _on_click(self, event: events.Click) -> None:
        if event.button == 3:
            event.stop()
            event.prevent_default()
            return
        if event.button == 1:
            line, node, path = self._node_for_mouse_event(event)
            now = time.monotonic()
            screen_pos = (event.screen_x, event.screen_y)

            # Absorb the second click of a rapid double-click on a folder so
            # both single-click and double-click expand/collapse cleanly without
            # bouncing back (including if collapsing shifts scroll_y under the pointer).
            if self._last_folder_toggle is not None:
                last_path, last_time, last_pos = self._last_folder_toggle
                if now - last_time <= self.DOUBLE_CLICK_SECONDS and (
                    (path is not None and path == last_path)
                    or (event.chain >= 2 and screen_pos == last_pos)
                ):
                    event.stop()
                    event.prevent_default()
                    self._last_folder_toggle = None
                    self._last_file_click = None
                    return

            if line is not None and node is not None and path is not None:
                if not node.allow_expand and path.is_file():
                    event.stop()
                    event.prevent_default()
                    self._last_folder_toggle = None
                    self.cursor_line = line
                    is_double = (
                        self._last_file_click is not None
                        and self._last_file_click[0] == path
                        and now - self._last_file_click[1] <= self.DOUBLE_CLICK_SECONDS
                    )
                    if is_double:
                        self._last_file_click = None
                        self.post_message(self.QuickOpenRequested(path))
                    elif event.chain <= 2:
                        self._last_file_click = (path, now)
                    else:
                        self._last_file_click = None
                    return
                if node.allow_expand and "line" in event.style.meta:
                    self._last_file_click = None
                    self._last_folder_toggle = (path, now, screen_pos)
                    return

            self._last_file_click = None
            self._last_folder_toggle = None
        # Textual dispatches `_on_click` along the MRO automatically;
        # calling `super()._on_click(event)` here would run `Tree._on_click` twice.


class ActionMenuScreen(ModalScreen[str | None]):
    """In-app fallback menu when Rex's native `rex_files_pick` action is unavailable."""

    DEFAULT_CSS = """
    ActionMenuScreen {
        align: center middle;
        background: $background 60%;
    }
    ActionMenuScreen > OptionList {
        width: 100%;
        max-height: 80%;
        border: solid $accent;
        background: $surface;
    }
    """
    BINDINGS = [("escape", "cancel", "Cancel"), ("q", "cancel", "Cancel")]

    def __init__(self, title: str, items: list[dict[str, str]]) -> None:
        super().__init__()
        self._title = title
        self._items = items

    def compose(self) -> ComposeResult:
        options = [Option(item["title"], id=item["id"]) for item in self._items]
        option_list = OptionList(*options)
        option_list.border_title = self._title
        yield option_list

    def on_mount(self) -> None:
        self.query_one(OptionList).focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)

    def on_click(self, event: events.Click) -> None:
        if event.widget is self:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class FileTree(App[None]):
    """A directory tree that follows the working directory of another pane."""

    CSS = """
    Screen { background: ansi_default; }
    DirectoryTree {
        background: ansi_default;
        padding: 0;
        /* A scrollbar is at least one cell wide, which is a lot in a narrow
           pane; hide it. The mouse wheel and the keyboard still scroll. */
        scrollbar-size-vertical: 0;
        scrollbar-size-horizontal: 0;
    }
    """
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("i", "insert_path", "Insert path"),
        ("o", "open_menu", "Open with…"),
        ("r", "sync_tree", "Refresh"),
    ]

    def __init__(
        self, anchor: str, session: str, width: int | None, side: str, tracker: DirectoryTracker
    ):
        super().__init__(ansi_color=True)
        self.anchor = anchor  # the pane whose directory we follow
        self.session = session
        self.width = width  # None: keep the width the pane already has
        self.side = side
        self.tracker = tracker
        self.events: asyncio.subprocess.Process | None = None
        self.preview_block: str | None = None  # the one preview pane we reuse
        self.quicklook_proc: subprocess.Popen[bytes] | None = None
        self._preview_lock = threading.Lock()

    def compose(self) -> ComposeResult:
        yield FileDirectoryTree(self.tracker.current or Path.cwd())

    def on_mount(self) -> None:
        self.query_one(FileDirectoryTree).focus()
        self.follow()
        if self.width:
            # The Rex app lays a new split out 50/50, but keeps a ratio set
            # afterwards, so the tree sets its own width once it is on screen.
            self.set_timer(0.3, self.apply_width)

    def apply_width(self) -> None:
        request = rex.resize_request(
            self.session, rex.current_block(), self.anchor, self.width or 0, self.side
        )
        self.run_worker(
            lambda: rex.run(
                "api",
                "call",
                "-s",
                self.session,
                "session.resize_pane",
                json.dumps(request),
                check=False,
            ),
            thread=True,
        )

    @work(exclusive=True)
    async def follow(self) -> None:
        """Re-root the tree on every cd in the followed pane; quit when it closes."""
        self.events = await asyncio.create_subprocess_exec(
            "rex",
            "events",
            "-s",
            self.anchor,
            "--json",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            limit=16 * 1024 * 1024,  # some events, such as clipboard copies, are large
        )
        assert self.events.stdout
        anchor_closed = False
        async for line in self.events.stdout:
            try:
                event = json.loads(line)["payload"]["event"]
                payload = event["payload"]
            except (ValueError, KeyError, TypeError):
                continue
            if not isinstance(payload, dict) or payload.get("block_id") != self.anchor:
                continue
            if event.get("type") == "block_closed" or payload.get("name") == "child_exited":
                anchor_closed = True
                break
            path = self.tracker.update(payload)
            if path is not None:
                self.query_one(FileDirectoryTree).path = path
        if anchor_closed:
            await asyncio.to_thread(self._close_preview_block)
        self.exit()

    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected) -> None:
        self._in_background(lambda: open_smart_default(Path(event.path)))

    def on_file_directory_tree_context_menu_requested(
        self, event: FileDirectoryTree.ContextMenuRequested
    ) -> None:
        root = Path(self.query_one(FileDirectoryTree).path)
        self.open_menu(event.path, root)

    def on_file_directory_tree_quick_open_requested(
        self, event: FileDirectoryTree.QuickOpenRequested
    ) -> None:
        self._in_background(lambda: open_smart_default(event.path))

    def _attempt(self, action: Callable[[], object]) -> None:
        """In a worker thread: run ACTION and show its error if it fails."""
        try:
            action()
        except (ActionError, rex.RexError, OSError) as e:
            self.call_from_thread(self.notify, str(e), severity="error")

    def _in_background(self, action: Callable[[], object]) -> None:
        """Run ACTION, which may take a while, without blocking the tree."""
        self.run_worker(lambda: self._attempt(action), thread=True)

    def _open_quicklook(self, path: Path) -> None:
        with self._preview_lock:
            if self.quicklook_proc and self.quicklook_proc.poll() is None:
                self.quicklook_proc.terminate()
            self.quicklook_proc = open_quicklook(path)

    def _close_preview_block(self) -> None:
        with self._preview_lock:
            block = self.preview_block
            self.preview_block = None
        if block:
            rex.close_block(block)

    def _open_terminal_preview(self, path: Path) -> None:
        with self._preview_lock:
            if self.preview_block:
                rex.close_block(self.preview_block)
                self.preview_block = None
            block = rex.run(
                "split",
                "-b",
                self.anchor,
                "--split=right",
                "--ratio",
                "50",
                "-c",
                str(path.parent),
                "--label",
                rex.PREVIEW_LABEL,
                "--env",
                "PAGER=less -R",
                "--",
                *preview_command(path),
            ).strip()
            self.preview_block = block or None

    def _run_chosen_action(self, action_id: str | None, path: Path, root: Path) -> None:
        if not action_id:
            return
        context = ActionContext(
            path,
            root,
            self.anchor,
            on_terminal_preview=self._open_terminal_preview,
            on_quicklook=self._open_quicklook,
            on_osc52=lambda text: self.call_from_thread(self.copy_to_clipboard, text),
        )
        self._attempt(lambda: execute_action(action_id, context))

    def _show_fallback_menu(self, path: Path, root: Path, items: list[dict[str, str]]) -> None:
        def on_dismiss(chosen: str | None) -> None:
            if chosen:
                self.run_worker(
                    lambda: self._run_chosen_action(chosen, path, root),
                    thread=True,
                )

        self.push_screen(ActionMenuScreen(path.name, items), on_dismiss)

    @work(thread=True, exclusive=True, group="menu")
    def open_menu(self, path: Path, root: Path) -> None:
        is_dir = path.is_dir()
        binary = False if is_dir else is_binary(path)
        apps = discover_apps(path, is_dir=is_dir, is_binary_file=binary)
        items = build_menu_items(path, root, apps=apps, is_dir=is_dir, is_binary_file=binary)
        chosen, supported = rex.pick(self.session, self.anchor, path.name, items)
        if supported:
            self._run_chosen_action(chosen, path, root)
        else:
            self.call_from_thread(self._show_fallback_menu, path, root, items)

    async def action_sync_tree(self) -> None:
        """List every open folder again, without waiting for the next check."""
        await self.query_one(FileDirectoryTree).sync(force=True)

    def action_open_menu(self) -> None:
        """Open the action / Open-with menu for the currently highlighted item."""
        tree = self.query_one(FileDirectoryTree)
        node = tree.cursor_node
        if node is None or node.data is None:
            return
        self.open_menu(Path(node.data.path), Path(tree.path))

    def action_insert_path(self) -> None:
        """Type the selected entry's path into the followed pane's command line."""
        tree = self.query_one(FileDirectoryTree)
        node = tree.cursor_node
        if node is None or node.data is None:
            return
        path, root = Path(node.data.path), Path(tree.path)
        self._in_background(lambda: insert_path(path, root, self.anchor))

    def on_unmount(self) -> None:
        if self.events and self.events.returncode is None:
            self.events.terminate()
        with self._preview_lock:
            if self.quicklook_proc and self.quicklook_proc.poll() is None:
                self.quicklook_proc.terminate()


def run_tree(anchor: str, session: str, width: int | None, side: str) -> None:
    # Find out where the followed pane is before the tree exists: re-rooting
    # while the first directory is still loading is not reliable.
    FileTree(anchor, session, width, side, track(anchor)).run()
