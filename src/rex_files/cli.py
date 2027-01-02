"""The rex-files command."""

from __future__ import annotations

import argparse
import os
import sys
from importlib import resources

from rex_files import __version__, rex

DEFAULT_WIDTH = 13
SIDES = ("left", "right")
INIT_TARGETS = {
    "zsh": "shell/rex-files.zsh",
    "bash": "shell/rex-files.bash",
    "lua": "lua/rex-files.lua",
}

DESCRIPTION = """\
Open a file tree in a narrow pane beside the current Rex pane. The tree follows
that pane: every cd there re-roots it. Click a folder to expand it, click a
file to select it, double-click (or press Space/Enter) on a file to open it in
its default app (Typora for Markdown, Zed for code/text), right-click (or press
o) to choose how to open it; press i to type the selected path into the shell,
r to refresh, and q to close the tree."""

EPILOG = """\
other commands:
  rex-files init zsh   print the zsh integration, for ~/.zshrc:
                         [[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
  rex-files init bash  print the bash integration, for ~/.bashrc:
                         [[ -n $REX_BLOCK ]] && eval "$(rex-files init bash)"
  rex-files init lua   print the Rex Lua action for ~/.config/rex/init.lua
  rex-files doctor     check Rex, shell/Lua integration, apps, and previewers
  rex-files auto       open the tree if this pane is alone in its window
  rex-files resume     turn a pane restored after a restart back into a tree

environment:
  REX_FILES_WIDTH      default width in percent (default 13)
  REX_FILES_SIDE       default side, left or right (default left)
  REX_FILES_MD_APP     app for Space on Markdown files (default Typora)
  REX_FILES_CODE_APP   app for Space on code/text files (default Zed)
  REX_FILES_AUTO=0     turn off opening and restoring trees in shell integration"""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    command = args[0] if args else ""
    no_arg_commands = {
        "auto": (auto, "Open the tree if this pane is alone in its window."),
        "resume": (resume, "Turn a restored tree pane back into a tree beside its partner."),
        "_adopt": (adopt, "Internal: relabel a pre-0.3.3 tree pane to the current label."),
    }
    try:
        if command == "init":
            return init(args[1:])
        if command == "doctor":
            return doctor(args[1:])
        if command in no_arg_commands:
            handler, description = no_arg_commands[command]
            argparse.ArgumentParser(
                prog=f"rex-files {command}", description=description
            ).parse_args(args[1:])
            return handler()
        if command == "_follow":
            return follow(args[1:])
        options = parse_open_args(args)
        open_tree(options.width, options.side)
        return 0
    except rex.RexError as e:
        print(f"rex-files: {e}", file=sys.stderr)
        return 1


def _percent(value: str) -> int:
    try:
        width = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {value!r}") from None
    if not 1 <= width <= 90:
        raise argparse.ArgumentTypeError("width must be between 1 and 90")
    return width


def _default_width() -> int:
    try:
        return _percent(os.environ.get("REX_FILES_WIDTH", str(DEFAULT_WIDTH)))
    except argparse.ArgumentTypeError:
        return DEFAULT_WIDTH


def _default_side() -> str:
    side = os.environ.get("REX_FILES_SIDE", "left")
    return side if side in SIDES else "left"


def parse_open_args(args: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="rex-files",
        usage="rex-files [-h] [-V] [WIDTH] [left|right]",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "width",
        nargs="?",
        type=_percent,
        default=_default_width(),
        metavar="WIDTH",
        help="width of the tree in percent of the split (default %(default)s)",
    )
    parser.add_argument(
        "side",
        nargs="?",
        choices=SIDES,
        default=_default_side(),
        help="which side of the current pane to open on (default %(default)s)",
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    if args[:1] and args[0] in SIDES:  # `rex-files right` means the default width
        args = [str(_default_width()), *args]
    return parser.parse_args(args)


def open_tree(width: int, side: str, anchor: str | None = None) -> None:
    """Split ANCHOR (default: this pane) and run the tree in the new pane."""
    anchor = anchor or rex.current_block()
    session = rex.session_id()
    rex.run(
        "split",
        "-b",
        anchor,
        f"--split={side}",
        "--ratio",
        str(width),
        "-c",
        os.getcwd(),
        "--label",
        rex.TREE_LABEL,
        "--env",
        "PATH",
        "--env",
        "REX_FILES_MD_APP",
        "--env",
        "REX_FILES_CODE_APP",
        "--",
        sys.executable,
        "-m",
        "rex_files",
        "_follow",
        anchor,
        session,
        str(width),
        side,
    )


def init(args: list[str]) -> int:
    if len(args) != 1 or args[0] not in INIT_TARGETS:
        print(f"usage: rex-files init {{{','.join(INIT_TARGETS)}}}", file=sys.stderr)
        return 2
    script = resources.files("rex_files").joinpath(INIT_TARGETS[args[0]])
    sys.stdout.write(script.read_text(encoding="utf-8"))
    return 0


def doctor(args: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="rex-files doctor",
        description="Check Rex connectivity, shell/Lua integration, apps, and preview tools.",
    )
    parser.add_argument("--json", action="store_true", help="output checks as JSON")
    options = parser.parse_args(args)
    from rex_files.doctor import format_report, run_checks

    checks = run_checks()
    print(format_report(checks, as_json=options.json))
    return 0 if all(c.status != "fail" for c in checks) else 1


def auto() -> int:
    """Open the tree beside this pane if it is the only pane in its window,
    that is, in a new tab or window but not in a split."""
    me = rex.current_block()
    layout = rex.session_layout(rex.session_id())
    if rex.window_block_count(layout, me) == 1:
        open_tree(_default_width(), _default_side(), me)
    return 0


def resume() -> int:
    """Turn this pane, a restored tree pane, back into a tree beside its partner.

    After a restart Rex restores the layout and labels but starts a plain shell
    in every pane; the shell integration runs `exec rex-files resume` in a pane
    with the label of a tree.
    """
    me = rex.current_block()
    session = rex.session_id()
    layout = rex.session_layout(session)
    anchor = rex.find_partner(layout, me)
    if anchor is None:
        if rex.block_labels(layout).get(me) != rex.TREE_LABEL:
            raise rex.RexError("nothing beside this pane to follow")
        # Nothing to follow. Rex keeps a pane whose program exits right after
        # it starts (to show startup errors), so close the pane explicitly.
        rex.close_block(me)
        return 0
    from rex_files.app import run_tree

    run_tree(anchor, session, None, "left")  # keep the width Rex restored
    return 0


def adopt() -> int:
    """Internal: give this pane, labelled as trees were up to 0.3.2, the label of today.

    Fails if there is no pane to follow beside it: then it is not a tree, but a
    pane that someone happened to call "files".
    """
    me = rex.current_block()
    if rex.find_partner(rex.session_layout(rex.session_id()), me) is None:
        return 1
    rex.rename_block(me, rex.TREE_LABEL)
    return 0


def follow(args: list[str]) -> int:
    """Internal: run the tree in a pane that open_tree created."""
    parser = argparse.ArgumentParser(prog="rex-files _follow")
    parser.add_argument("anchor")
    parser.add_argument("session")
    parser.add_argument("width", type=_percent)
    parser.add_argument("side", choices=SIDES)
    options = parser.parse_args(args)
    from rex_files.app import run_tree

    run_tree(options.anchor, options.session, options.width, options.side)
    return 0
