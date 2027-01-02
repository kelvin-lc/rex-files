# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [0.3.4] - 2027-01-02

### Fixed

- Auto-opening the sidebar in a new tab no longer takes keyboard focus away from the shell.
- Failed file opens (such as `rex open` when Remote Control is disabled, or a missing file) now
  show an error notification instead of failing silently.
- Newly opened sidebars inherit `PATH`, `REX_FILES_MD_APP`, and `REX_FILES_CODE_APP` from the
  calling shell, and terminal previews launch `bat` / `glow` by their resolved paths.
- Linux directories no longer offer "Open with default app" (`rex open` rejects directories).
- `rex-files auto --help` and `rex-files resume --help` print help instead of running, and
  `rex-files resume` refuses to close a lone pane that is not labelled as a tree.
- Clicking a broken symlink or named pipe only selects it instead of opening it, and named pipes
  no longer hang the tree or block exit.
- The tree keeps following `cd` after `exec bash` replaces a reporting shell in place, and ignores
  directories reported over `ssh` even without a hostname.
- The zsh hook works under `setopt nounset`, both shell hooks skip the `rex block inspect` check
  in nested shells, `rex-files doctor` detects active pane integration regardless of where it was
  loaded from and handles empty `XDG_CONFIG_HOME`, and stale `REX_BLOCK` reports a clean error.

## [0.3.3] - 2027-01-01

### Added

- The tree shows files and folders that appear or disappear on disk within two seconds, and
  `r` refreshes it at once. Open folders, the cursor, and the scroll position are kept.

### Fixed

- Open folders no longer collapse when a command runs in a directory reached through a symlink,
  or when a command or subshell runs elsewhere, as in `(cd build && make)`. The directory the
  shell reports now wins over the working directory of whatever runs in the foreground.
- A directory reported from another machine, as by a shell over ssh, no longer moves the tree to
  a local directory of the same name.
- `i` and "Copy relative path" give a relative path below a symlinked directory too.
- A pane you labelled `preview` yourself is no longer closed, and a lone one labelled `files` no
  longer replaced, when its shell starts. Trees and previews now use the labels `rex-files` and
  `rex-files-preview`; trees from earlier versions are relabelled after the next restart.
- Safari is in the "Open with" menu even when it is not the default browser.
- `i` no longer blocks the tree while Rex answers, and works for names that start with `-`, as
  does the terminal preview.
- An action that fails shows its error instead of failing silently or closing the tree.
- A single click on a folder expands or collapses it once instead of twice, and a double-click
  no longer bounces it back (#11).

### Changed

- Requires Textual 8: a new major version may change what the tree builds on.

### Removed

- `REX_FILES_PREVIEW`. It has had no effect since 0.2.0, when a click stopped opening a preview;
  the menu offers both Quick Look and the terminal preview.

## [0.3.2] - 2026-12-25

### Added

- `rex-files init bash` integration (`~/.bashrc`) for automatic sidebar open in new tabs,
  session restore (`exec rex-files resume`), and leftover `preview` pane cleanup on Linux and
  macOS bash shells.
- Debian / Ubuntu `batcat` detection in terminal split previews and `rex-files doctor`.
- OSC 52 clipboard copying (`App.copy_to_clipboard`) so remote Linux Rex Server users copy
  paths straight into their connected Rex client's clipboard without a local display server.

### Fixed

- Follow `cd` automatically on default Linux shells (such as Ubuntu `bash`) that do not emit
  OSC 7 by handling Rex's `process_changed` events (`foreground.cwd`) and falling back to
  `block call process` in `block_pwd()`.
- Prevent Linux clipboard helpers (`xclip` / `wl-copy` / `xsel`) from leaking errors into the
  TUI screen when no display is active, and fall through cleanly across available clipboard
  tools when one fails.
- Close any open `preview` split pane automatically when the followed shell pane exits.
- Detect `~/.bashrc` and show Linux-appropriate preview install hints in `rex-files doctor`.

## [0.3.1] - 2026-12-23

### Changed

- Localized all native right-click picker (`rex.ui.pick`) titles, subtitles, detail badges,
  and filter placeholder text to English (`Open with ...`, `Reveal in Finder`, `Quick Look`,
  `Terminal split preview`, `Insert path into shell`, `Copy relative/absolute path`).
- Added an animated English live demo (`docs/demo.gif`) and refreshed `docs/screenshot.png`
  and `docs/context-menu.jpg` in both READMEs.

## [0.3.0] - 2026-12-22

### Added

- `rex-files doctor` (and `--json`) to check Rex CLI/server connectivity, `$REX_BLOCK`,
  zsh integration, `rex_files_pick` Lua picker status, default apps (`Typora` / `Zed`),
  and terminal preview tools (`bat` / `glow` / `qlmanage`).
- Custom animated SVG banner (`docs/banner.svg`), right-click native picker showcase
  (`docs/context-menu.jpg`), and `1280×640` GitHub social preview (`docs/social-preview.png`).
- `CONTRIBUTING.md`, GitHub Issue/PR templates, and `.github/dependabot.yml`.

### Changed

- Redesigned English and Chinese READMEs with a coding-agent quick-setup prompt, platform
  and Rex compatibility notes, controls/configuration tables, and an architecture diagram.

## [0.2.0] - 2026-12-22

### Added

- Right-click (or `o`) context menu powered by Rex's native command-palette picker
  (`rex.ui.pick`), with an in-app modal fallback when the Lua action is not configured.
- `rex-files init lua` to print the `rex_files_pick` action for `~/.config/rex/init.lua`.
- Dynamic macOS application discovery (`Finder`, `Typora`, `Zed`, browsers, editors, etc.),
  Quick Look preview, terminal split preview, and copy relative/absolute path actions.
- Smart default external open on double-click, `Space`, or `Enter` on files (`Typora` for
  Markdown, `Zed` for code/text, system default for binary files), configurable via
  `REX_FILES_MD_APP` and `REX_FILES_CODE_APP`.
- `REX_FILES_PREVIEW` (`auto`, `quicklook`, `terminal`) and Quick Look window reuse across
  consecutive previews.

### Changed

- Left single-click on a file now selects it without opening a terminal preview pane; folders
  continue to expand and collapse on single click or `Space`.

## [0.1.0] - 2026-12-21

### Added

- File tree in a narrow Rex pane that follows the working directory of the pane beside it.
- Folders expand in place on click.
- File preview in a pane beside the shell: `bat` for text, `glow` for Markdown, Quick Look
  (macOS) or `rex open` for binary files.
- `i` types the selected path into the shell's command line.
- Width and side as arguments, with `REX_FILES_WIDTH` and `REX_FILES_SIDE` defaults.
- zsh integration (`rex-files init zsh`): opens a tree in each new tab or window and restores
  trees after a restart.

[0.3.4]: https://github.com/kelvin-lc/rex-files/compare/v0.3.3...v0.3.4
[0.3.3]: https://github.com/kelvin-lc/rex-files/compare/v0.3.2...v0.3.3
[0.3.2]: https://github.com/kelvin-lc/rex-files/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/kelvin-lc/rex-files/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/kelvin-lc/rex-files/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/kelvin-lc/rex-files/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/kelvin-lc/rex-files/releases/tag/v0.1.0
