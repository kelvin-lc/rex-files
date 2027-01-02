<p align="center">
  <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/banner.svg" alt="rex-files: a live file tree sidebar for Rex that follows your shell's cd and opens a native Rex picker on right-click" width="100%">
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

**A live file tree sidebar, built natively for [Rex](https://www.superlogical.com/rex).**
It docks in a narrow pane beside your shell, **tracks every `cd` in real time**, launches
Markdown and code directly in your desktop apps on double-click or <kbd>Space</kbd>, and opens
**Rex's native command-palette picker** on right-click with Finder, installed macOS apps, Quick
Look, and terminal preview.

> [!NOTE]
> `rex-files` is an independent community project. It is not made by, affiliated with, or endorsed
> by Superlogical, the makers of Rex.

## Showcase

<p align="center">
  <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/demo.gif" alt="rex-files demo: live cd tracking in Rex, inserting a path with i, and opening the native Rex command-palette picker" width="100%">
  <br>
  <em>Live <code>cd</code> sync → insert path with <kbd>i</kbd> → native Rex right-click picker (<code>rex.ui.pick</code>) with dynamic macOS apps</em>
</p>

<details>
<summary><strong>Static screenshots</strong></summary>

<table>
  <tr>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/screenshot.png" alt="rex-files sidebar following a zsh pane in Rex" width="100%">
      <p align="center"><em>Narrow sidebar synced live with your shell's working directory</em></p>
    </td>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/kelvin-lc/rex-files/main/docs/context-menu.jpg" alt="Right-click native Rex command-palette menu with Quick Look, Finder, Typora, Zed, and more" width="100%">
      <p align="center"><em>Native Rex picker (<code>rex.ui.pick</code>) with dynamic macOS apps</em></p>
    </td>
  </tr>
</table>

</details>

## Platform support & Rex compatibility

- **macOS** is the primary supported platform — dynamic app discovery via LaunchServices, Finder
  integration, Quick Look, and configurable smart defaults (`Typora` for Markdown, `Zed` for
  code/text).
- **Linux** supports the directory tree, automatic `cd` tracking (via `pwd_changed` and
  `process_changed`, so even plain bash works out of the box), terminal previews (`bat` /
  `batcat` / `glow` / `less`), remote clipboard copy via OSC 52, `rex open`, and shell auto-open /
  restore for both **zsh** and **bash**.
- **Rex compatibility**: tested on **Rex 1.0.1** (control API rev 31). Native right-click picker
  (`rex.ui.pick`) requires API rev 17+; older servers automatically fall back to an in-app modal.

Run `rex-files doctor` at any time to inspect your Rex server, shell hook, Lua picker action,
configured apps, and previewers.

## 🚀 Set it up: paste this to your agent

Open your coding agent (Claude Code, Codex, Antigravity, etc.) **inside a Rex terminal pane** and
paste:

```text
Set up rex-files (https://github.com/kelvin-lc/rex-files) for me.

1. Check prerequisites before installing:
   - Running inside a Rex pane (`rex whoami --json` works and $REX_BLOCK is set)
   - `uv` (or `pipx` + Python 3.10+) is installed
2. Install with `uv tool install rex-files` (or upgrade with `uv tool upgrade rex-files`).
3. Add shell integration if not already configured:
   - zsh (`~/.zshrc`): `[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"`
   - bash (`~/.bashrc`): `[[ -n $REX_BLOCK ]] && eval "$(rex-files init bash)"`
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

To try the unreleased `main` branch instead, install from
`git+https://github.com/kelvin-lc/rex-files`.

Enable automatic sidebar open in new tabs and layout restore after restarts:

```zsh
# ~/.zshrc (zsh)
[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"
```

```bash
# ~/.bashrc (bash)
[[ -n $REX_BLOCK ]] && eval "$(rex-files init bash)"
```

Enable Rex's native floating picker for the right-click menu (optional; falls back to an in-app
modal menu without it):

```sh
mkdir -p ~/.config/rex
rex-files init lua >> ~/.config/rex/init.lua
rex config reload
```

Verify your setup:

```sh
rex-files doctor
```

### Upgrade & uninstall

```sh
uv tool upgrade rex-files      # upgrade (or pipx upgrade rex-files)
uv tool uninstall rex-files    # uninstall (then remove the shell rc and init.lua snippets)
```

</details>

## Features

- **Real-time `cd` tracking.** Subscribes to Rex's `pwd_changed` and `process_changed` event stream
  for the adjacent shell pane and re-roots the tree automatically — works even on default Linux
  shells without OSC 7 configuration.
- **Native Rex right-click menu.** Right-click any file or folder (or press <kbd>o</kbd>) to
  trigger Rex's floating command-palette picker (`rex.ui.pick`) — no cramped text clipping inside a
  narrow sidebar. Includes Finder, dynamically discovered macOS apps, Quick Look, terminal split
  preview (`bat` / `glow`), and copy/insert path actions.
- **Intentional click & keyboard ergonomics.** Single-click a file to select it; double-click or
  press <kbd>Space</kbd> / <kbd>Enter</kbd> to open Markdown in **Typora**, code/text in **Zed**,
  and binary files in their system default app.
- **Always current.** Files that appear or disappear on disk, whoever creates them, show up within
  two seconds. Open folders, the cursor, and the scroll position stay where they are.
- **Zero-friction path insertion.** Press <kbd>i</kbd> to type the shell-quoted relative path
  directly onto your terminal's command line.
- **Automatic lifecycle.** Opens automatically in new tabs, restores cleanly after Rex restarts
  (via shell integration), and closes itself when its paired shell pane exits.

## Usage

Open manually inside any Rex pane:

```sh
rex-files            # open on the left, 13% wide
rex-files 20         # 20% wide
rex-files 25 right   # on the right
rex-files doctor     # check Rex, shell hook, Lua picker, apps, and previewers
rex-files --help     # show all commands and options
```

### Controls

| Input | Action |
| --- | --- |
| Click folder, or <kbd>Space</kbd> / <kbd>Enter</kbd> | Expand or collapse folder |
| Single-click file | Select file |
| Double-click file, or <kbd>Space</kbd> / <kbd>Enter</kbd> | Open in default app (Typora for Markdown, Zed for code/text, system default for binary) |
| Right-click, or <kbd>o</kbd> | Open native action / "Open with" menu |
| <kbd>i</kbd> | Insert selected relative path into the shell pane |
| <kbd>r</kbd> | Refresh now (new and deleted files also show up by themselves) |
| <kbd>q</kbd> | Close the sidebar |

### Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `REX_FILES_WIDTH` | `13` | Default sidebar width as a percentage of the split (`1`–`90`) |
| `REX_FILES_SIDE` | `left` | Default side (`left` or `right`) |
| `REX_FILES_MD_APP` | `Typora` | macOS app for double-click / <kbd>Space</kbd> on Markdown (empty = system default) |
| `REX_FILES_CODE_APP` | `Zed` | macOS app for double-click / <kbd>Space</kbd> on code/text (empty = system default) |
| `REX_FILES_AUTO` | `1` | Set to `0` to disable automatic open and restore in zsh and bash |

Export these variables in your shell rc file **before** the `rex-files init` line so newly opened
sidebars inherit them.

### Diagnostics

```text
$ rex-files doctor
rex-files 0.3.3 (darwin)
  ✓ rex      Rex 1.0.1 (API rev 31)
  ✓ pane     REX_BLOCK=block:...
  ✓ zsh      configured in ~/.zshrc
  ✓ picker   rex_files_pick loaded (native Rex command-palette menu)
  ✓ apps     Markdown: Typora (/Applications/Typora.app); Code: Zed (/Applications/Zed.app)
  ✓ preview  bat, glow, qlmanage
```

Pass `--json` for structured output in scripts or agent workflows.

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

- `rex-files` creates a split via `rex split`, labels the pane `rex-files`, and sets its width with
  `session.resize_pane`.
- The tree streams `rex events -s <anchor> --json`, re-rooting when the shell changes
  directory and exiting cleanly when the paired pane closes. What the shell reports (`pwd_changed`)
  wins; the working directory of its process (`process_changed`) stands in for shells that report
  nothing. Commands, subshells, and remote shells that run elsewhere do not move the tree.
- Right-click invokes the `rex_files_pick` Lua action (`rex.ui.pick`) so the action menu floats
  natively over the Rex window instead of clipping inside a narrow column; when unavailable, it
  falls back automatically to a Textual modal screen.
- After a Rex restart, the shell hook checks the restored pane's label: `rex-files` runs
  `exec rex-files resume` to reattach beside its partner pane, and leftover `rex-files-preview`
  panes close.

## Limitations

- Sync is one-way: browsing folders in the sidebar does not `cd` your shell.
- Automatic open and restart restore currently support zsh and bash (the sidebar itself works with
  any shell).
- The shell hook queries Rex for the pane label on each new shell inside Rex (tens of milliseconds;
  no-op outside Rex).

## Contributing

See [CONTRIBUTING.md](https://github.com/kelvin-lc/rex-files/blob/main/CONTRIBUTING.md) for the
module architecture, local setup, and check commands. Issues and PRs are welcome, especially for
additional shells and Linux support.

## License

[MIT](https://github.com/kelvin-lc/rex-files/blob/main/LICENSE).
Rex is a product of Superlogical. `rex-files` is independent and unaffiliated.
