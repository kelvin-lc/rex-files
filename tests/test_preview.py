from pathlib import Path

from rex_files.preview import is_binary, preview_command


def test_text_file_is_not_binary(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("print('hi')\n")
    assert not is_binary(f)


def test_file_with_nul_bytes_is_binary(tmp_path):
    f = tmp_path / "x.png"
    f.write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0")
    assert is_binary(f)


def test_missing_file_is_not_binary(tmp_path):
    assert not is_binary(tmp_path / "missing")


def everything(name: str) -> str:
    return f"/usr/bin/{name}"


def nothing(name: str) -> None:
    return None


def test_markdown_uses_glow():
    assert preview_command(Path("/d/README.md"), everything) == ["glow", "--pager", "README.md"]


def test_code_uses_bat_without_quitting_on_short_files():
    command = preview_command(Path("/d/main.py"), everything)
    assert command[0] == "bat"
    assert "--paging=always" in command
    assert not any("-F" in part for part in command)
    assert command[-1] == "main.py"


def test_code_uses_batcat_on_debian_ubuntu():
    command = preview_command(
        Path("/d/main.py"),
        lambda name: "/usr/bin/batcat" if name == "batcat" else None,
    )
    assert command == ["batcat", "--paging=always", "--pager=less -R", "main.py"]


def test_falls_back_to_less():
    assert preview_command(Path("/d/README.md"), nothing) == ["less", "-R", "README.md"]


def test_file_name_that_looks_like_an_option():
    for which in (everything, nothing):
        assert preview_command(Path("/d/-x.md"), which)[-1] == "./-x.md"
        assert preview_command(Path("/d/-x.py"), which)[-1] == "./-x.py"
