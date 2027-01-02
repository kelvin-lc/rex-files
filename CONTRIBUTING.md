# Contributing to rex-files

Thanks for helping improve `rex-files`!

## Quick start

Requirements: Python 3.10+ and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/kelvin-lc/rex-files
cd rex-files
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

To test your local checkout live inside Rex:

```sh
uv tool install --editable .
rex-files doctor
```

After editing code, press `q` in an open `files` pane and run `rex-files` again (or open a new
Rex tab) to pick up your changes.

## Architecture

`src/rex_files/` keeps Rex I/O, macOS app discovery, and pure decision logic cleanly separated so
unit tests run deterministically on both macOS and Linux without a live Rex server.

```text
src/rex_files/
├── cli.py              CLI entrypoint (`rex-files`, `init`, `doctor`, `auto`, `resume`)
├── app.py              Textual UI (`FileDirectoryTree`, `FileTree`, `ActionMenuScreen`)
├── follow.py           Which directory the followed shell is in, worked out from Rex events
├── actions.py          macOS app discovery (NSWorkspace), menu actions, smart default open
├── preview.py          Binary detection, Quick Look, terminal pager command selection
├── doctor.py           Environment & integration diagnostics (`rex-files doctor`)
├── rex.py              Rex CLI wrapper, layout JSON queries, `rex.ui.pick` client
├── lua/rex-files.lua   Rex Lua action (`rex_files_pick`) printed by `rex-files init lua`
└── shell/              zsh and bash auto-open & restart-restore hooks printed by `rex-files init`
```

## Guidelines

- **Keep pure logic testable without Rex or macOS.** Pass `platform`, `which`, `resolve_app`,
  `env`, or `rex_run` as injectable arguments so the tests pass anywhere. CI runs them on
  Ubuntu with Python 3.10 and 3.14; run them on macOS yourself when you change macOS code.
- **Keep dependencies minimal.** Currently `textual` is the only runtime dependency; prefer the
  standard library and OS-native tools over adding new packages.
- **Run all checks before opening a PR:**
  ```sh
  uv run ruff check .
  uv run ruff format --check .
  uv run pytest
  ```
- **Use Conventional Commits** for commit messages and PR titles (e.g. `feat(tree): ...`,
  `fix(preview): ...`, `docs: ...`).
