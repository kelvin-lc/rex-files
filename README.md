<p align="center">
  <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/banner.svg" alt="rex-files: a Warp-style file tree sidebar for Rex that follows your shell's cd and opens a native Rex picker on right-click" width="100%">
</p>

<p align="center">
  <a href="https://github.com/kelvin-lc/rex-files/actions/workflows/ci.yml"><img src="https://github.com/kelvin-lc/rex-files/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/rex-files/"><img src="https://img.shields.io/pypi/v/rex-files.svg" alt="PyPI"></a>
  <a href="https://pypi.org/project/rex-files/"><img src="https://img.shields.io/pypi/pyversions/rex-files.svg" alt="Python 3.10+"></a>
  <a href="https://github.com/kelvin-lc/rex-files/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
</p>

<p align="center">
  <strong>English</strong> · <a href="https://github.com/kelvin-lc/rex-files/blob/main/README.zh-CN.md">简体中文</a>
</p>

# rex-files

**A Warp-style file tree sidebar, for [Rex](https://www.superlogical.com/rex).**
It sits in a narrow pane beside your shell, **follows every `cd`**, opens Markdown and code directly
in your desktop apps on double-click or <kbd>Space</kbd>, and pops **Rex's native command-palette
picker** on right-click with Finder, Typora, Zed, Quick Look, and terminal preview.

> [!NOTE]
> `rex-files` is an independent project. It is not made by, affiliated with, or endorsed by
> Superlogical, the makers of Rex.

## Showcase

<table>
  <tr>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/screenshot.png" alt="rex-files sidebar following a zsh pane in Rex" width="100%">
      <p align="center"><em>Narrow sidebar following your shell's working directory</em></p>
    </td>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/context-menu.jpg" alt="Right-click native Rex command-palette menu with Finder, Typora, Zed, and more" width="100%">
      <p align="center"><em>Right-click native Rex picker (<code>rex.ui.pick</code>) with macOS apps</em></p>
    </td>
  </tr>
</table>

## Platform support & Rex compatibility

- **macOS** is the primary supported platform (dynamic app discovery via LaunchServices, Finder,
  Quick Look, and smart defaults for Typora / Zed).
- **Linux** works for the tree, `cd` following, terminal previews, and `rex open`; automatic
  open/restore currently targets zsh. Contributions for Linux and other shells are welcome.
- **Rex compatibility**: tested on **Rex 1.0.1** (API rev 31; `rex.ui.pick` requires rev 17+).

Run `rex-files doctor` at any time to verify your Rex server, zsh integration, Lua picker action,
configured apps, and preview tools.

## 🚀 Set it up: paste this to your agent

Open your coding agent (Claude Code, Codex, Antigravity, etc.) **inside a Rex terminal pane** and
paste:

```text
Set up rex-files (https://github.com/kelvin-lc/rex-files) for me.

1. Check prerequisites before installing:
   - Running inside a Rex pane (`rex whoami --json` works and $REX_BLOCK is set)
   - `uv` (or `pipx` + Python 3.10+) is installed
2. Install with `uv tool install rex-files` (or upgrade with `uv tool upgrade rex-files`).
3. If `~/.zshrc` does not already include `rex-files init zsh`, add:
     [[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
4. If `~/.config/rex/init.lua` does not already define `rex_files_pick`, append
   `rex-files init lua` to `~/.config/rex/init.lua` and run `rex config reload`.
5. Run `rex-files doctor` and report the full check results.
```

<details>
<summary><strong>Manual install, upgrade, and uninstall</strong></summary>

### Install

```sh
uv tool install rex-files
# or
pipx install rex-files
```

To try the latest unreleased `main` branch instead, install from
`git+https://github.com/kelvin-lc/rex-files`.

Enable automatic open in new tabs and restore after restarts in `~/.zshrc`:

```zsh
[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
```

Enable Rex's native floating picker for the right-click menu (optional; falls back to an in-app
modal menu without it):

```sh
mkdir -p ~/.config/rex
rex-files init lua >> ~/.config/rex/init.lua
rex config reload
```

Verify everything is wired up:

```sh
rex-files doctor
```

### Upgrade & uninstall

```sh
uv tool upgrade rex-files      # upgrade (or pipx upgrade rex-files)
uv tool uninstall rex-files    # uninstall (then remove the ~/.zshrc and init.lua snippets)
```

</details>

## Features

- **Follows your shell.** Every `cd` in the pane beside it re-roots the tree via Rex's
  `pwd_changed` events.
- **Right-click native "Open with" menu.** Right-click any file or folder (or press <kbd>o</kbd>)
  to pop Rex's native command-palette picker (`rex.ui.pick`) with Finder, dynamically discovered
  macOS apps (Typora, Zed, browsers, editors, etc.), Quick Look, terminal split preview
  (`bat` / `glow`), and copy/insert path actions.
- **Smart default open.** Single-click a file to select it; double-click or press <kbd>Space</kbd>
  / <kbd>Enter</kbd> to open Markdown in **Typora**, code/text in **Zed**, and binary files in
  their system default app.
- **Types paths for you.** Press <kbd>i</kbd> to insert the shell-quoted relative path right onto
  your terminal prompt.
- **Opens itself and survives restarts.** With the zsh integration, every new tab or window gets a
  sidebar automatically and comes back after Rex restarts.
- **Cleans up after itself.** Closing your shell pane closes its tree automatically.

## Usage

Open manually in any Rex pane:

```sh
rex-files            # open on the left, 13% wide
rex-files 20         # 20% wide
rex-files 25 right   # on the right
rex-files doctor     # verify Rex, zsh, Lua picker, apps, and previewers
rex-files --help     # all commands and options
```

### Controls

| Input | Action |
| --- | --- |
| Click folder, or <kbd>Space</kbd> / <kbd>Enter</kbd> | Expand or collapse folder |
| Single-click file | Select file |
| Double-click file, or <kbd>Space</kbd> / <kbd>Enter</kbd> | Open in default app (Typora for Markdown, Zed for code/text, system default for binary) |
| Right-click, or <kbd>o</kbd> | Open native action / "Open with" menu |
| <kbd>i</kbd> | Insert selected path into the shell pane |
| <kbd>q</kbd> | Close the sidebar |

### Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `REX_FILES_WIDTH` | `13` | Default sidebar width as a percentage of the split (`1`–`90`) |
| `REX_FILES_SIDE` | `left` | Default side (`left` or `right`) |
| `REX_FILES_MD_APP` | `Typora` | macOS app for double-click / <kbd>Space</kbd> on Markdown (empty = system default) |
| `REX_FILES_CODE_APP` | `Zed` | macOS app for double-click / <kbd>Space</kbd> on code/text (empty = system default) |
| `REX_FILES_PREVIEW` | `auto` | Preview mode (`auto`, `quicklook`, or `terminal`) |
| `REX_FILES_AUTO` | `1` | Set to `0` to disable automatic open and restore in zsh |

### Diagnostics

```text
$ rex-files doctor
rex-files 0.2.0 (darwin)
  ✓ rex      Rex 1.0.1 (API rev 31)
  ✓ pane     REX_BLOCK=block:...
  ✓ zsh      configured in ~/.zshrc
  ✓ picker   rex_files_pick loaded (native Rex command-palette menu)
  ✓ apps     Markdown: Typora (/Applications/Typora.app); Code: Zed (/Applications/Zed.app)
  ✓ preview  bat, glow, qlmanage
```

Pass `--json` for machine-readable output.

## How it works

```text
  Shell pane (anchor)                         files pane (Textual)
  ┌──────────────────────────┐                ┌──────────────────────────┐
  │ $ cd src/                │─ pwd_changed ─▶│ FileDirectoryTree        │
  │                          │  (rex events)  │  • 1×Click   select      │
  │                          │◀─ rex send ────│  • i         insert path │
  └──────────────────────────┘                │  • 2×Click / Space       │
                                              │      └─▶ Typora / Zed    │
                                              │  • Right-click / o       │
                                              │      └─▶ rex.ui.pick     │
                                              └──────────────────────────┘
```

- `rex-files` splits the current pane with `rex split`, labels the new pane `files`, and sets its
  width via `session.resize_pane`.
- The tree subscribes to `rex events -s <anchor> --json`, re-roots on `pwd_changed`, and exits
  when the followed pane closes.
- Right-click invokes the `rex_files_pick` Lua action (`rex.ui.pick`) so the menu floats natively
  over the Rex window instead of clipping inside a narrow sidebar; if the action is not loaded, it
  falls back gracefully to a Textual modal screen.
- After a Rex restart, the zsh integration inspects the restored pane's label: `files` runs
  `exec rex-files resume` to reattach beside its partner pane, and leftover `preview` panes close.

## Limitations

- Following is one-way: navigating in the tree does not `cd` your shell.
- Automatic open and restore currently support zsh only (the tree itself runs in any shell).
- The zsh hook queries Rex for the pane label on each new shell inside Rex (tens of milliseconds;
  no-op outside Rex).

## Contributing

See [CONTRIBUTING.md](https://github.com/kelvin-lc/rex-files/blob/main/CONTRIBUTING.md) for the
module architecture, local development workflow, and test commands. Issues and PRs are welcome,
especially for other shells and Linux support.

## License

[MIT](https://github.com/kelvin-lc/rex-files/blob/main/LICENSE).
Rex is a product of Superlogical. `rex-files` is independent and unaffiliated.
