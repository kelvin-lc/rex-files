# rex-files

[![CI](https://github.com/kelvin-lc/rex-files/actions/workflows/ci.yml/badge.svg)](https://github.com/kelvin-lc/rex-files/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

English | [简体中文](README.zh-CN.md)

A Warp-style file tree sidebar for the [Rex](https://www.superlogical.com/rex) terminal.
It sits in a narrow pane beside your shell and **follows your `cd`**.

```
┌ files ─────────┬ zsh ~/code/app ─────────────────────────────┬ preview ──────────────────┐
│ 📂 app         │ ➜ app cd src                                │   │ File: main.py         │
│ ├── 📂 src     │ ➜ src                                       │ 1 │ def main():           │
│ │   ├── 📄 m…  │                                             │ 2 │     print("hi")       │
│ │   └── 📄 u…  │                                             │                           │
│ ├── 📁 tests   │                                             │                           │
│ └── 📄 READ…   │                                             │                           │
└────────────────┴─────────────────────────────────────────────┴───────────────────────────┘
```

> rex-files is an independent project. It is not made by or affiliated with Superlogical, the
> makers of Rex.

## Features

- **Follows your shell.** Every `cd` in the pane beside it re-roots the tree, using the
  `pwd_changed` events Rex reports for each pane.
- **Expands in place.** Click a folder to open or close it, as in Warp or an editor's sidebar.
- **Previews files.** Click a file to show it in a pane next to your shell: `bat` for code,
  `glow` for Markdown, `less` as a fallback. Images, PDFs and other binary files open in
  Quick Look on macOS. Clicking another file replaces the preview; `q` closes it.
- **Types paths for you.** Press `i` to put the selected path on your shell's command line.
- **Opens itself** in every new tab or window, and **comes back after a restart** (with the
  zsh integration).
- **Cleans up after itself.** Closing your shell pane closes its tree.

## Requirements

- Rex 1.0 or later, with the `rex` command on your `PATH` (it is, inside Rex panes)
- Python 3.10 or later, installed through [uv](https://docs.astral.sh/uv/) or pipx
- Optional: [`bat`](https://github.com/sharkdp/bat) and [`glow`](https://github.com/charmbracelet/glow)
  for nicer previews (`brew install bat glow`)
- zsh, for the automatic open and restore (the tree itself works in any shell)

## Install

```sh
uv tool install git+https://github.com/kelvin-lc/rex-files
# or
pipx install git+https://github.com/kelvin-lc/rex-files
```

Then, to open a tree in every new tab and restore trees after a restart, add this to
`~/.zshrc`:

```zsh
[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
```

## Usage

In a Rex pane:

```sh
rex-files            # open on the left, 13% wide
rex-files 20         # 20% wide
rex-files 25 right   # on the right
```

| In the tree | |
| --- | --- |
| Click a folder, or <kbd>Enter</kbd> | expand or collapse it |
| Click a file, or <kbd>Enter</kbd> | preview it (<kbd>q</kbd> in the preview closes it) |
| <kbd>i</kbd> | type the selected path into the shell beside the tree |
| <kbd>q</kbd> | close the tree |

### Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `REX_FILES_WIDTH` | `13` | default width, in percent of the split |
| `REX_FILES_SIDE` | `left` | default side, `left` or `right` |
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

## License

[MIT](LICENSE)
