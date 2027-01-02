import os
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


def test_fifo_is_treated_as_binary_without_blocking(tmp_path):
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe)
    assert is_binary(pipe)


def test_symlink_follows_target_regular_file(tmp_path):
    target = tmp_path / "note.txt"
    target.write_text("hello\n")
    link = tmp_path / "link.txt"
    link.symlink_to(target)
    assert not is_binary(link)


def everything(name: str) -> str:
    return f"/usr/bin/{name}"


def nothing(name: str) -> None:
    return None


def test_markdown_uses_glow():
    assert preview_command(Path("/d/README.md"), everything) == [
        "/usr/bin/glow",
        "--pager",
        "README.md",
    ]


def test_code_uses_bat_without_quitting_on_short_files():
    command = preview_command(Path("/d/main.py"), everything)
    assert command[0] == "/usr/bin/bat"
    assert "--paging=always" in command
    assert not any("-F" in part for part in command)
    assert command[-1] == "main.py"


def test_code_uses_batcat_on_debian_ubuntu():
    command = preview_command(
        Path("/d/main.py"),
        lambda name: "/usr/bin/batcat" if name == "batcat" else None,
    )
    assert command == ["/usr/bin/batcat", "--paging=always", "--pager=less -R", "main.py"]


def test_falls_back_to_less():
    assert preview_command(Path("/d/README.md"), nothing) == ["less", "-R", "README.md"]
    assert preview_command(
        Path("/d/README.md"),
        lambda name: "/usr/local/bin/less" if name == "less" else None,
    ) == ["/usr/local/bin/less", "-R", "README.md"]


def test_file_name_that_looks_like_an_option():
    for which in (everything, nothing):
        assert preview_command(Path("/d/-x.md"), which)[-1] == "./-x.md"
        assert preview_command(Path("/d/-x.py"), which)[-1] == "./-x.py"
