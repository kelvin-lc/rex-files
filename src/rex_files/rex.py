"""Talking to Rex: its CLI and the layout of a session.

Everything that runs the `rex` command lives here. The functions that only read
a session's JSON are pure, so they can be tested without Rex.
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Iterator
from typing import Any

TREE_LABEL = "rex-files"
PREVIEW_LABEL = "rex-files-preview"
# Labels up to 0.3.2. People use these names for panes of their own as well.
OLD_TREE_LABEL = "files"
OLD_PREVIEW_LABEL = "preview"
PICK_ACTION = "rex_files_pick"

Layout = dict[str, Any]


class RexError(RuntimeError):
    """A rex command failed, or we are not running inside a Rex pane."""


def run(*args: str, check: bool = True, timeout: float = 10) -> str:
    """Run `rex ARGS...` and return its standard output.

    With check=False, failures are ignored and an empty string is returned.
    """
    try:
        done = subprocess.run(
            ["rex", *args], capture_output=True, text=True, timeout=timeout, check=check
        )
    except FileNotFoundError as e:
        if not check:
            return ""
        raise RexError("the rex command was not found on PATH") from e
    except subprocess.CalledProcessError as e:
        raise RexError(e.stderr.strip() or f"rex {args[0]} failed") from e
    except subprocess.TimeoutExpired as e:
        if not check:
            return ""
        raise RexError(f"rex {args[0]} timed out") from e
    return done.stdout


def current_block() -> str:
    """The ID of the Rex pane this process runs in."""
    block = os.environ.get("REX_BLOCK")
    if not block:
        raise RexError("run this inside a Rex pane (REX_BLOCK is not set)")
    return block


def session_id() -> str:
    try:
        data = json.loads(run("whoami", "--json"))
    except ValueError as e:
        raise RexError("rex whoami returned invalid JSON") from e
    sid = data.get("session_id") if isinstance(data, dict) else None
    if not isinstance(sid, str) or not sid:
        raise RexError("could not determine current Rex session (REX_BLOCK may be stale)")
    return sid


def session_layout(session: str) -> Layout:
    return json.loads(run("session", "inspect", session, "--json"))


def block_call(block: str, method: str) -> dict[str, Any]:
    """Call a read-only METHOD of BLOCK, such as `pwd`; {} if it fails."""
    try:
        result = json.loads(run("block", "call", "-b", block, method, timeout=5))
    except (RexError, ValueError):
        return {}
    return result if isinstance(result, dict) else {}


def close_block(block: str) -> None:
    run("block", "close", block, check=False)


def rename_block(block: str, label: str) -> None:
    run("block", "rename", block, label)


def parse_pick_response(output: str) -> tuple[str | None, bool]:
    """Parse JSON returned by `rex do rex_files_pick --json`.

    Returns (chosen_id, supported). When supported is False, the caller can
    fall back to an in-app menu.
    """
    try:
        data = json.loads(output)
    except ValueError:
        return None, False
    if not isinstance(data, dict):
        return None, False
    payload = data.get("result") if isinstance(data.get("result"), dict) else data
    chosen = payload.get("id")
    why = payload.get("why")
    if isinstance(chosen, str):
        return chosen, True
    if why in (None, "cancelled", "timeout", "busy"):
        return None, True
    return None, False


def pick(
    session: str,
    block: str,
    title: str,
    items: list[dict[str, str]],
    *,
    placeholder: str = "Filter actions or apps…",
    timeout: float = 300,
) -> tuple[str | None, bool]:
    """Show Rex's native command-palette picker via the `rex_files_pick` action."""
    payload = json.dumps({"title": title, "placeholder": placeholder, "items": items})
    try:
        output = run(
            "do",
            "-s",
            session,
            "-b",
            block,
            PICK_ACTION,
            "--args",
            payload,
            "--json",
            "--timeout",
            f"{int(timeout)}s",
            check=True,
            timeout=timeout + 5,
        )
    except RexError:
        return None, False
    return parse_pick_response(output)


# Pure functions over `rex session inspect --json`.


def _layers(layout: Layout) -> Iterator[tuple[dict[str, Any], dict[str, Any]]]:
    for window in layout.get("windows", []):
        for layer in window.get("layers", []):
            yield window, layer


def block_labels(layout: Layout) -> dict[str, str]:
    return {
        block["block_id"]: block.get("label", "")
        for _, layer in _layers(layout)
        for block in layer.get("blocks", [])
    }


def window_block_count(layout: Layout, block: str) -> int:
    """How many panes share a window with BLOCK (itself included); 0 if not found."""
    for window in layout.get("windows", []):
        ids = [b["block_id"] for layer in window.get("layers", []) for b in layer.get("blocks", [])]
        if block in ids:
            return len(ids)
    return 0


def _leaves(node: dict[str, Any]) -> Iterator[str]:
    if "block_id" in node:
        yield node["block_id"]
    elif "split" in node:
        yield from _leaves(node["split"]["before"])
        yield from _leaves(node["split"]["after"])


def find_partner(layout: Layout, block: str) -> str | None:
    """The pane a tree pane BLOCK sits beside: the first pane on the other side
    of the split that holds BLOCK directly, skipping other tree and preview panes.
    """
    labels = block_labels(layout)

    def first_shell(blocks: Iterator[str]) -> str | None:
        ours = (TREE_LABEL, OLD_TREE_LABEL, PREVIEW_LABEL)
        shells = [b for b in blocks if labels.get(b) not in ours]
        # A pane called "preview" may be an old preview or not: take another if there is one.
        return min(shells, key=lambda b: labels.get(b) == OLD_PREVIEW_LABEL, default=None)

    def search(node: dict[str, Any]) -> str | None:
        split = node.get("split")
        if not split:
            return None
        before, after = split["before"], split["after"]
        for mine, other in ((before, after), (after, before)):
            if mine.get("block_id") == block:
                return first_shell(_leaves(other))
        return search(before) or search(after)

    for _, layer in _layers(layout):
        found = search(layer.get("layout", {}))
        if found:
            return found
    return None


def resize_request(session: str, tree: str, anchor: str, width: int, side: str) -> dict[str, Any]:
    """Arguments for session.resize_pane that give TREE WIDTH percent of its split."""
    share = width / 100
    first = side in ("left", "above")  # the tree is the left/top part of the split
    return {
        "session_id": session,
        "before_block_id": tree if first else anchor,
        "after_block_id": anchor if first else tree,
        "direction": "horizontal" if side in ("left", "right") else "vertical",
        "ratio": share if first else 1 - share,
    }
