import shutil
import subprocess

import pytest

from rex_files import __version__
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


@pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh is not installed")
def test_zsh_integration_parses(tmp_path, capsys):
    main(["init", "zsh"])
    script = tmp_path / "rex-files.zsh"
    script.write_text(capsys.readouterr().out)
    subprocess.run(["zsh", "-n", str(script)], check=True)


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not installed")
def test_bash_integration_parses(tmp_path, capsys):
    main(["init", "bash"])
    script = tmp_path / "rex-files.bash"
    script.write_text(capsys.readouterr().out)
    subprocess.run(["bash", "-n", str(script)], check=True)
