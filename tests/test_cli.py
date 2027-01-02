import os
import pty
import select
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from rex_files import __version__, rex
from rex_files.cli import DEFAULT_WIDTH, main, parse_open_args


def test_defaults(monkeypatch):
    monkeypatch.delenv("REX_FILES_WIDTH", raising=False)
    monkeypatch.delenv("REX_FILES_SIDE", raising=False)
    options = parse_open_args([])
    assert (options.width, options.side) == (DEFAULT_WIDTH, "left")


def test_width_and_side():
    options = parse_open_args(["25", "right"])
    assert (options.width, options.side) == (25, "right")


def test_side_alone_keeps_the_default_width(monkeypatch):
    monkeypatch.delenv("REX_FILES_WIDTH", raising=False)
    options = parse_open_args(["right"])
    assert (options.width, options.side) == (DEFAULT_WIDTH, "right")


def test_defaults_from_the_environment(monkeypatch):
    monkeypatch.setenv("REX_FILES_WIDTH", "20")
    monkeypatch.setenv("REX_FILES_SIDE", "right")
    options = parse_open_args([])
    assert (options.width, options.side) == (20, "right")


@pytest.mark.parametrize("bad", [["0"], ["91"], ["wide"], ["13", "up"]])
def test_rejects_bad_arguments(bad):
    with pytest.raises(SystemExit):
        parse_open_args(bad)


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert __version__ in capsys.readouterr().out


def test_open_outside_rex_fails_cleanly(monkeypatch, capsys):
    monkeypatch.delenv("REX_BLOCK", raising=False)
    assert main([]) == 1
    assert "inside a Rex pane" in capsys.readouterr().err


def test_open_tree_forwards_env_variables(monkeypatch):
    calls: list[tuple[str, ...]] = []
    monkeypatch.setenv("REX_BLOCK", "block:anchor")
    monkeypatch.setattr(rex, "session_id", lambda: "session:1")
    monkeypatch.setattr(rex, "run", lambda *args, **_kw: calls.append(args) or "")

    assert main(["20", "right"]) == 0
    assert len(calls) == 1
    args = calls[0]
    sep = args.index("--")
    flags = args[:sep]
    env_pairs = [flags[i + 1] for i, flag in enumerate(flags) if flag == "--env"]
    assert env_pairs == ["PATH", "REX_FILES_MD_APP", "REX_FILES_CODE_APP"]
    assert "--focus=false" not in flags


def test_auto_opens_tree_without_stealing_focus(monkeypatch):
    calls: list[tuple[str, ...]] = []
    monkeypatch.setenv("REX_BLOCK", "block:me")
    monkeypatch.setattr(rex, "session_id", lambda: "session:1")
    monkeypatch.setattr(rex, "session_layout", lambda _session: layout("shell"))
    monkeypatch.setattr(rex, "run", lambda *args, **_kw: calls.append(args) or "")

    assert main(["auto"]) == 0
    assert len(calls) == 1
    flags = calls[0][: calls[0].index("--")]
    assert "--focus=false" in flags


def layout(*labels: str) -> dict:
    """A window with these panes side by side; the first one is `block:me`."""
    ids = ["block:me", "block:other"][: len(labels)]
    leaves = [{"block_id": i} for i in ids]
    tree = {"split": {"before": leaves[0], "after": leaves[1]}} if len(labels) > 1 else leaves[0]
    blocks = [{"block_id": i, "label": label} for i, label in zip(ids, labels, strict=True)]
    return {"windows": [{"layers": [{"layout": tree, "blocks": blocks}]}]}


@pytest.mark.parametrize("command", ["auto", "resume", "_adopt"])
def test_no_arg_commands_accept_help_without_running(command, monkeypatch, capsys):
    monkeypatch.setattr(
        rex, "run", lambda *_a, **_k: pytest.fail(f"rex should not run for {command} --help")
    )
    with pytest.raises(SystemExit) as exc:
        main([command, "--help"])
    assert exc.value.code == 0
    assert f"rex-files {command}" in capsys.readouterr().out


@pytest.mark.parametrize("args", [["auto", "extra"], ["resume", "--unknown"], ["_adopt", "1"]])
def test_no_arg_commands_reject_extra_args(args, monkeypatch):
    monkeypatch.setattr(
        rex, "run", lambda *_a, **_k: pytest.fail(f"rex should not run for {args!r}")
    )
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2


@pytest.mark.parametrize(
    ("label", "status", "closed"),
    [
        (rex.TREE_LABEL, 0, ["block:me"]),
        ("shell", 1, []),
        ("", 1, []),
    ],
)
def test_resume_closes_only_a_lone_tree_pane(monkeypatch, capsys, label, status, closed):
    calls: list[str] = []
    monkeypatch.setenv("REX_BLOCK", "block:me")
    monkeypatch.setattr(rex, "session_id", lambda: "session:1")
    monkeypatch.setattr(rex, "session_layout", lambda _session: layout(label))
    monkeypatch.setattr(rex, "close_block", calls.append)

    assert main(["resume"]) == status
    assert calls == closed
    if status:
        assert "nothing beside this pane" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("labels", "status", "renamed"),
    [
        (("files", "shell"), 0, [("block:me", "rex-files")]),
        (("files",), 1, []),  # someone's own pane
    ],
)
def test_adopt_relabels_only_a_tree(monkeypatch, labels, status, renamed):
    calls = []
    monkeypatch.setenv("REX_BLOCK", "block:me")
    monkeypatch.setattr(rex, "session_id", lambda: "session:1")
    monkeypatch.setattr(rex, "session_layout", lambda _session: layout(*labels))
    monkeypatch.setattr(rex, "rename_block", lambda *args: calls.append(args))
    assert main(["_adopt"]) == status
    assert calls == renamed


@pytest.mark.parametrize("shell", ["zsh", "bash"])
def test_integration_uses_the_labels_of_the_app(shell, capsys):
    main(["init", shell])
    script = capsys.readouterr().out
    for label in (rex.TREE_LABEL, rex.PREVIEW_LABEL, rex.OLD_TREE_LABEL):
        assert f"""*'"{label}"'*)""" in script
    assert f"""*'"{rex.OLD_PREVIEW_LABEL}"'*)""" not in script


def test_init_zsh_prints_the_integration(capsys):
    assert main(["init", "zsh"]) == 0
    script = capsys.readouterr().out
    assert "exec rex-files resume" in script
    assert "rex-files auto" in script


def test_init_bash_prints_the_integration(capsys):
    assert main(["init", "bash"]) == 0
    script = capsys.readouterr().out
    assert "exec rex-files resume" in script
    assert "rex-files auto" in script


def test_init_lua_prints_picker_action(capsys):
    assert main(["init", "lua"]) == 0
    script = capsys.readouterr().out
    assert 'name = "rex_files_pick"' in script
    assert "rex.ui.pick" in script


def test_init_rejects_other_shells(capsys):
    assert main(["init", "fish"]) == 2


def test_doctor_command_outputs_json(monkeypatch, capsys):
    from rex_files import doctor as doctor_mod

    monkeypatch.setattr(
        doctor_mod,
        "run_checks",
        lambda: [doctor_mod.Check(name="rex", status="ok", detail="Rex 1.0.1")],
    )
    assert main(["doctor", "--json"]) == 0
    out = capsys.readouterr().out
    assert '"ok": true' in out
    assert '"name": "rex"' in out


def _run_shell_hook_in_pty(shell: str, script: Path, env: dict[str, str]) -> tuple[int, str]:
    master, slave = pty.openpty()
    body = f'source "{script}"; printf "PANE=%s\\n" "${{_REX_FILES_PANE:-}}"'
    cmd = (
        [shell, "-f", "-i", "-u", "-c", body]
        if shell == "zsh"
        else [shell, "--norc", "--noprofile", "-i", "-u", "-c", body]
    )
    proc = subprocess.Popen(
        cmd,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        env=env,
        close_fds=True,
        start_new_session=True,
    )
    os.close(slave)
    chunks: list[bytes] = []
    try:
        deadline = time.monotonic() + 10
        while True:
            remaining = max(0.0, deadline - time.monotonic())
            ready, _, _ = select.select([master], [], [], remaining)
            if not ready:
                proc.kill()
                break
            try:
                data = os.read(master, 4096)
            except OSError:
                break
            if not data:
                break
            chunks.append(data)
        proc.wait(timeout=5)
    finally:
        os.close(master)
    return proc.returncode, b"".join(chunks).decode("utf-8", errors="replace")


@pytest.mark.parametrize("shell", ["zsh", "bash"])
def test_shell_integration_runs_under_nounset_and_skips_nested_shells(shell, tmp_path, capsys):
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} is not installed")
    main(["init", shell])
    script = tmp_path / f"rex-files.{shell}"
    script.write_text(capsys.readouterr().out)
    subprocess.run([shell, "-n", str(script)], check=True)

    stub_bin = tmp_path / "bin"
    stub_bin.mkdir()
    log = tmp_path / "calls.log"
    for name, extra in (
        ("rex", 'printf \'{"block":{"label":"shell"}}\\n\''),
        ("rex-files", ""),
    ):
        stub = stub_bin / name
        stub.write_text(f'#!/bin/sh\necho "{name} $*" >> "{log}"\n{extra}\n')
        stub.chmod(0o755)

    base_env = {
        "PATH": f"{stub_bin}:{os.environ.get('PATH', '/usr/bin:/bin')}",
        "HOME": str(tmp_path),
        "REX_BLOCK": "block:1",
    }

    # Fresh pane: runs inspect + auto and records _REX_FILES_PANE without nounset errors.
    code, out = _run_shell_hook_in_pty(shell, script, base_env)
    assert code == 0, out
    assert "PANE=block:1" in out
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if log.exists() and "rex-files auto" in log.read_text():
            break
        time.sleep(0.02)
    calls = log.read_text().splitlines()
    assert "rex block inspect block:1 --json" in calls
    assert "rex-files auto" in calls

    # Nested shell in the same pane: skips both inspect and auto.
    log.unlink()
    code, out = _run_shell_hook_in_pty(shell, script, {**base_env, "_REX_FILES_PANE": "block:1"})
    assert code == 0, out
    assert "PANE=block:1" in out
    assert not log.exists()
