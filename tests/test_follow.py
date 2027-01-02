from pathlib import Path

import pytest

from rex_files.follow import DirectoryTracker, split_report


def process(pid: int, name: str, cwd: Path, argv0: str | None = None) -> dict:
    return {"pid": pid, "name": name, "argv0": argv0 or name, "cwd": str(cwd)}


def runs(*args, **kwargs) -> dict:
    """A process_changed event."""
    return {"name": "process_changed", "payload": {"foreground": process(*args, **kwargs)}}


def report(pwd: object, pid: int = 1, name: str = "zsh", host: str = "mac.lan") -> dict:
    return {"pwd": f"file://{host}{pwd}", "owner": {"pid": pid, "name": name}}


def reports(*args, **kwargs) -> dict:
    """A pwd_changed event."""
    return {"name": "pwd_changed", "payload": report(*args, **kwargs)}


@pytest.fixture
def dirs(tmp_path):
    """Two real directories, and a symlink to the first."""
    real, other, link = tmp_path / "real", tmp_path / "other", tmp_path / "link"
    real.mkdir()
    other.mkdir()
    link.symlink_to(real)
    return real, other, link


@pytest.fixture
def zsh(dirs):
    """Follows a zsh that reports its directory, started in the symlink."""
    real, _, link = dirs
    tracker = DirectoryTracker(hostname="mac.lan")
    shell = process(1, "zsh", real, "-zsh")
    login = {"pid": 0, "name": "login"}
    tracker.start(report(link), {"foreground": shell, "ancestors": [login], "child": login})
    return tracker


@pytest.fixture
def bash(dirs):
    """Follows a bash that never reports its directory."""
    tracker = DirectoryTracker(hostname="mac.lan")
    shell = process(1, "bash", dirs[0], "-bash")
    tracker.start({}, {"foreground": shell, "child": shell})
    return tracker


@pytest.mark.parametrize(
    ("pwd", "expected"),
    [
        ("file://host.lan/Users/me/code", ("host.lan", "/Users/me/code")),
        ("file://host.lan/Users/me/My%20Dir", ("host.lan", "/Users/me/My Dir")),
        ("file://host.lan/tmp/%E5%9C%BA%E6%99%AF", ("host.lan", "/tmp/场景")),
        ("file:///tmp/a#b?c", ("", "/tmp/a#b?c")),
        ("file://[bad/tmp", ("[bad", "/tmp")),
        ("/plain/path", ("", "/plain/path")),
    ],
)
def test_split_report(pwd, expected):
    host, path = split_report(pwd)
    assert (host, str(path)) == expected


def test_commands_in_a_symlinked_directory_do_not_move_the_tree(zsh, dirs):
    real, _, link = dirs
    assert zsh.current == link
    assert zsh.update(runs(2, "sleep", real)) is None
    assert zsh.update(reports(link)) is None
    assert zsh.update(runs(1, "zsh", real, "-zsh")) is None
    assert zsh.current == link


def test_cd_moves_the_tree(zsh, dirs):
    assert zsh.update(reports(dirs[1])) == dirs[1]
    assert zsh.update(reports(dirs[1])) is None


def test_commands_and_subshells_elsewhere_do_not_move_the_tree(zsh, bash, dirs):
    _, other, _ = dirs
    for tracker, shell in ((zsh, "zsh"), (bash, "bash")):
        assert tracker.update(runs(2, "make", other)) is None
        # `(cd other; make; true)`: a copy of the shell, waiting for make
        assert tracker.update(runs(3, shell, other, f"-{shell}")) is None


def test_directory_on_another_machine_is_ignored(zsh, dirs):
    _, other, link = dirs
    assert zsh.update(reports(other, 9, "ssh", host="server")) is None
    assert zsh.update(reports(other, 9, "ssh", host="")) is None
    assert (
        zsh.update(
            {
                "name": "pwd_changed",
                "payload": {"pwd": str(other), "owner": {"pid": 9, "name": "ssh"}},
            }
        )
        is None
    )
    assert zsh.current == link


def test_exec_replaces_reporting_shell_with_silent_shell(zsh, dirs):
    real, other, _ = dirs
    # `exec bash` keeps PID 1, drops OSC 7 reporting, and changes argv0.
    assert zsh.update(runs(1, "bash", other, "bash")) == other
    # A subshell of the replaced bash is still ignored.
    assert zsh.update(runs(2, "bash", real, "bash")) is None
    assert zsh.current == other


def test_shell_that_started_under_an_old_host_name_is_followed(zsh, dirs):
    assert zsh.update(reports(dirs[1], host="dhcp-17.office")) == dirs[1]


@pytest.mark.parametrize("host", ["", "localhost", "mac.lan", "Mac.local"])
def test_names_of_this_machine(dirs, host):
    tracker = DirectoryTracker(hostname="mac.lan")
    assert tracker.update(reports(dirs[0], 9, "yazi", host=host)) == dirs[0]


def test_report_without_an_owner_is_followed(dirs):
    tracker = DirectoryTracker(hostname="mac.lan")
    event = {"name": "pwd_changed", "payload": {"pwd": str(dirs[0])}}
    assert tracker.update(event) == dirs[0]


def test_shell_that_never_reports_is_followed_by_its_process(bash, dirs):
    real, other, _ = dirs
    assert bash.current == real
    assert bash.update(runs(1, "bash", other, "-bash")) == other


def test_silent_shells_inside_a_reporting_one_are_followed(zsh, dirs):
    _, other, link = dirs
    for pid in (5, 6):  # twice: the second one is not a subshell of the first
        assert zsh.update(runs(pid, "bash", link)) is None
        assert zsh.update(runs(pid, "bash", other)) == other
        assert zsh.update(runs(1, "zsh", link, "-zsh")) is None
        assert zsh.update(reports(link)) == link


def test_start_prefers_the_inner_shell_over_an_old_report(dirs):
    real, other, _ = dirs
    tracker = DirectoryTracker(hostname="mac.lan")
    outer = process(1, "zsh", real, "-zsh")
    inner = process(2, "bash", other)
    tracker.start(report(real), {"foreground": inner, "ancestors": [outer], "child": outer})
    assert tracker.current == other


def test_start_ignores_where_a_running_command_is(dirs):
    real, other, _ = dirs
    tracker = DirectoryTracker(hostname="mac.lan")
    shell = process(1, "bash", real)
    command = process(2, "make", other)
    tracker.start({}, {"foreground": command, "ancestors": [shell], "child": shell})
    assert tracker.current == real


def test_start_with_an_unknown_shell(dirs):
    real, other, _ = dirs
    tracker = DirectoryTracker(hostname="mac.lan")
    shell = process(1, "xonsh", real)
    tracker.start({}, {"foreground": shell, "child": shell})
    assert tracker.current == real
    assert tracker.update(runs(1, "xonsh", other)) == other


def test_missing_directories_and_malformed_events_are_ignored(zsh, dirs, tmp_path):
    for event in (
        reports(tmp_path / "missing"),
        {"name": "pwd_changed", "payload": {}},
        {"name": "pwd_changed", "payload": None},
        {"name": "process_changed", "payload": {"foreground": None}},
        {"name": "title_changed", "payload": {"title": "bash"}},
        {},
    ):
        assert zsh.update(event) is None
    assert zsh.current == dirs[2]


def test_start_without_any_answer_from_rex():
    assert DirectoryTracker().start({}, {}) is None
