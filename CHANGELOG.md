# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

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

[0.1.0]: https://github.com/kelvin-lc/rex-files/releases/tag/v0.1.0
