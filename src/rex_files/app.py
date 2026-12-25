"""The file tree itself: a Textual app that runs inside the tree pane."""

from __future__ import annotations

import asyncio
import json
import shlex
import subprocess
import threading
import time
from pathlib import Path

from textual import events, work
from textual.app import App, ComposeResult
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import DirectoryTree, OptionList
from textual.widgets.directory_tree import DirEntry
from textual.widgets.option_list import Option
from textual.widgets.tree import TreeNode

from rex_files import rex
from rex_files.actions import (
    build_menu_items,
    discover_apps,
    execute_action,
    open_smart_default,
)
from rex_files.preview import is_binary, open_quicklook, preview_command, should_use_quicklook


class FileDirectoryTree(DirectoryTree):
    """DirectoryTree with single-click select, double-click/Space open, and right-click menu."""

    DOUBLE_CLICK_SECONDS = 0.45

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
    ]

    def __init__(self, anchor: str, session: str, width: int | None, side: str, start: Path):
        super().__init__(ansi_color=True)
        self.anchor = anchor  # the pane whose directory we follow
        self.session = session
        self.width = width  # None: keep the width the pane already has
        self.side = side
        self.start = start
        self.events: asyncio.subprocess.Process | None = None
        self.preview_block: str | None = None  # the one preview pane we reuse
        self.quicklook_proc: subprocess.Popen[bytes] | None = None
        self._preview_lock = threading.Lock()

    def compose(self) -> ComposeResult:
        yield FileDirectoryTree(self.start)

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
            path = rex.extract_event_pwd(payload)
            if path is not None:
                tree = self.query_one(FileDirectoryTree)
                if path.is_dir() and path != Path(tree.path):
                    tree.path = path
        if anchor_closed:
            await asyncio.to_thread(self._close_preview_block)
        self.exit()

    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected) -> None:
        self.run_worker(lambda: open_smart_default(Path(event.path)), thread=True)

    def on_file_directory_tree_context_menu_requested(
        self, event: FileDirectoryTree.ContextMenuRequested
    ) -> None:
        root = Path(self.query_one(FileDirectoryTree).path)
        self.open_menu(event.path, root)

    def on_file_directory_tree_quick_open_requested(
        self, event: FileDirectoryTree.QuickOpenRequested
    ) -> None:
        self.run_worker(lambda: open_smart_default(event.path), thread=True)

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
                check=False,
            ).strip()
            self.preview_block = block or None

    @work(thread=True, exclusive=True, group="preview")
    def preview(self, path: Path) -> None:
        if should_use_quicklook(path):
            self._open_quicklook(path)
            return
        self._open_terminal_preview(path)

    def _run_chosen_action(self, action_id: str | None, path: Path, root: Path) -> None:
        if not action_id:
            return
        execute_action(
            action_id,
            path,
            root,
            self.anchor,
            on_terminal_preview=self._open_terminal_preview,
            on_quicklook=self._open_quicklook,
            on_osc52=lambda text: self.call_from_thread(self.copy_to_clipboard, text),
        )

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
        path = Path(node.data.path)
        try:
            shown = str(path.relative_to(Path(tree.path)))
        except ValueError:
            shown = str(path)
        rex.run("send", "-b", self.anchor, shlex.quote(shown) + " ", check=False)

    def on_unmount(self) -> None:
        if self.events and self.events.returncode is None:
            self.events.terminate()
        with self._preview_lock:
            if self.quicklook_proc and self.quicklook_proc.poll() is None:
                self.quicklook_proc.terminate()


def run_tree(anchor: str, session: str, width: int | None, side: str) -> None:
    # Start where the followed pane is now. Read it before the tree exists:
    # re-rooting while the first directory is still loading is not reliable.
    start = rex.block_pwd(anchor) or Path.cwd()
    FileTree(anchor, session, width, side, start).run()
