"""The file tree itself: a Textual app that runs inside the tree pane."""

from __future__ import annotations

import asyncio
import json
import shlex
from pathlib import Path

from textual import work
from textual.app import App, ComposeResult
from textual.widgets import DirectoryTree

from rex_files import rex
from rex_files.preview import is_binary, open_binary, preview_command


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
    BINDINGS = [("q", "quit", "Quit"), ("i", "insert_path", "Insert path")]

    def __init__(self, anchor: str, session: str, width: int | None, side: str, start: Path):
        super().__init__(ansi_color=True)
        self.anchor = anchor  # the pane whose directory we follow
        self.session = session
        self.width = width  # None: keep the width the pane already has
        self.side = side
        self.start = start
        self.events: asyncio.subprocess.Process | None = None
        self.preview_block: str | None = None  # the one preview pane we reuse

    def compose(self) -> ComposeResult:
        yield DirectoryTree(self.start)

    def on_mount(self) -> None:
        self.query_one(DirectoryTree).focus()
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
        async for line in self.events.stdout:
            try:
                event = json.loads(line)["payload"]["event"]
                payload = event["payload"]
            except (ValueError, KeyError, TypeError):
                continue
            if not isinstance(payload, dict) or payload.get("block_id") != self.anchor:
                continue
            if event.get("type") == "block_closed":
                break
            name = payload.get("name")
            if name == "pwd_changed":
                path = rex.pwd_to_path(payload["payload"]["pwd"])
                tree = self.query_one(DirectoryTree)
                if path.is_dir() and path != Path(tree.path):
                    tree.path = path
            elif name == "child_exited":
                break
        self.exit()

    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected) -> None:
        self.preview(Path(event.path))

    @work(thread=True, exclusive=True, group="preview")
    def preview(self, path: Path) -> None:
        if is_binary(path):
            open_binary(path)
            return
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

    def action_insert_path(self) -> None:
        """Type the selected entry's path into the followed pane's command line."""
        tree = self.query_one(DirectoryTree)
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


def run_tree(anchor: str, session: str, width: int | None, side: str) -> None:
    # Start where the followed pane is now. Read it before the tree exists:
    # re-rooting while the first directory is still loading is not reliable.
    start = rex.block_pwd(anchor) or Path.cwd()
    FileTree(anchor, session, width, side, start).run()
