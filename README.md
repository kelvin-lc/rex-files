# rex-files

[![CI](https://github.com/kelvin-lc/rex-files/actions/workflows/ci.yml/badge.svg)](https://github.com/kelvin-lc/rex-files/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/rex-files.svg)](https://pypi.org/project/rex-files/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/kelvin-lc/rex-files/blob/main/LICENSE)

English | [简体中文](https://github.com/kelvin-lc/rex-files/blob/main/README.zh-CN.md)

A Warp-style file tree sidebar for the [Rex](https://www.superlogical.com/rex) terminal.
It sits in a narrow pane beside your shell and **follows your `cd`**.

![rex-files beside a zsh pane in Rex](https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/screenshot.png)

> rex-files is an independent project. It is not made by or affiliated with Superlogical, the
> makers of Rex.

## Features

- **Follows your shell.** Every `cd` in the pane beside it re-roots the tree, using the
  `pwd_changed` events Rex reports for each pane.
- **Expands in place.** Click a folder to open or close it, as in Warp or an editor's sidebar.
- **Right-click "Open with" menu.** Right-click any file or folder (or press `o`) to open Rex's
  native command-palette picker with Finder, installed macOS apps (such as Typora and Zed),
  Quick Look, terminal split preview (`bat` / `glow`), and copy/insert path actions.
- **Opens files cleanly.** Single-click a file to select it; double-click or press `Space` /
  `Enter` to open Markdown in Typora, code/text in Zed, and other files in their system default
  app. Terminal preview (`bat` / `glow` / `less`) and Quick Look remain one click away in the
  right-click menu.
- **Types paths for you.** Press `i` to put the selected path on your shell's command line.
- **Opens itself** in every new tab or window, and **comes back after a restart** (with the
  zsh integration).
- **Cleans up after itself.** Closing your shell pane closes its tree.

## Requirements

- Rex 1.0 or later, with the `rex` command on your `PATH` (it is, inside Rex panes)
- [uv](https://docs.astral.sh/uv/) (it brings its own Python) or pipx with Python 3.10 or later
- Optional: [`bat`](https://github.com/sharkdp/bat) and [`glow`](https://github.com/charmbracelet/glow)
  for nicer previews (`brew install bat glow`)
- zsh, for the automatic open and restore (the tree itself works in any shell)

## Install

```sh
uv tool install rex-files
# or
pipx install rex-files
```

To try the latest unreleased code instead, install from
`git+https://github.com/kelvin-lc/rex-files`.

Then, to open a tree in every new tab and restore trees after a restart, add this to
`~/.zshrc`:

```zsh
[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
```

To use Rex's native floating picker for the right-click menu (optional; falls back to an in-app
menu without it), add the Lua action to `~/.config/rex/init.lua` and reload Rex:

```sh
rex-files init lua >> ~/.config/rex/init.lua
rex config reload
```

To upgrade, run `uv tool upgrade rex-files` (or `pipx upgrade rex-files`). To uninstall, run
`uv tool uninstall rex-files` (or `pipx uninstall rex-files`) and remove the line from
`~/.zshrc`.

## Usage

In a Rex pane:

```sh
rex-files            # open on the left, 13% wide
rex-files 20         # 20% wide
rex-files 25 right   # on the right
rex-files --help     # all commands and options
```

| In the tree | |
| --- | --- |
| Click a folder, or <kbd>Space</kbd> / <kbd>Enter</kbd> | expand or collapse it |
| Click a file | select it |
| Double-click a file, or <kbd>Space</kbd> / <kbd>Enter</kbd> | open it in its default app (Typora for Markdown, Zed for code/text) |
| Right-click, or <kbd>o</kbd> | open the action / "Open with" menu (Finder, apps, Quick Look, terminal preview, copy path) |
| <kbd>i</kbd> | type the selected path into the shell beside the tree |
| <kbd>q</kbd> | close the tree |

### Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `REX_FILES_WIDTH` | `13` | default width, in percent of the split |
| `REX_FILES_SIDE` | `left` | default side, `left` or `right` |
| `REX_FILES_MD_APP` | `Typora` | macOS app used on double-click / `Space` for Markdown files (set empty for system default) |
| `REX_FILES_CODE_APP` | `Zed` | macOS app used on double-click / `Space` for code/text files (set empty for system default) |
| `REX_FILES_PREVIEW` | `auto` | preview mode (`auto`, `quicklook`, or `terminal`) |
| `REX_FILES_AUTO` | `1` | set to `0` to stop the zsh integration from opening and restoring trees |

## How it works

- `rex-files` splits the current pane with `rex split`, labels the new pane `files`, and runs
  the tree there. The tree is a [Textual](https://textual.textualize.io/) `DirectoryTree`.
- The tree subscribes to `rex events` for the pane it follows and re-roots on each
  `pwd_changed`. It quits when that pane's shell exits or the pane is closed.
- The Rex app lays a new split out 50/50, but keeps a ratio set afterwards, so the tree sets its
  own width with `session.resize_pane` once it is on screen.
- After a restart Rex restores the layout and pane labels but starts a plain shell in every
  pane. The zsh integration checks the label of the pane it starts in: a `files` pane runs
  `exec rex-files resume`, which finds the pane it sits beside and follows it again; a leftover
  `preview` pane closes.

## Limitations

- Tested on macOS with Rex 1.0.1. Linux should work but has not been tried yet.
- Following is one way: browsing in the tree does not change your shell's directory.
- Automatic open and restore are zsh only for now. Contributions for other shells are welcome.
- The shell integration asks Rex for the pane's label on every new zsh, which takes a few
  tens of milliseconds inside Rex and nothing outside it.

## Development

```sh
git clone https://github.com/kelvin-lc/rex-files
cd rex-files
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv tool install --editable .   # try your changes in Rex
```

## Contributing

Issues and pull requests are welcome, especially for other shells and for Linux.

## License

[MIT](https://github.com/kelvin-lc/rex-files/blob/main/LICENSE)
