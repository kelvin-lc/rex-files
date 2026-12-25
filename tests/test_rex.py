from pathlib import Path

import pytest

from rex_files import rex


def block(block_id: str, label: str) -> dict:
    return {"block_id": block_id, "label": label}


def window(layout: dict, *blocks: dict) -> dict:
    return {"window_id": "window:1", "layers": [{"layout": layout, "blocks": list(blocks)}]}


def split(before: dict, after: dict) -> dict:
    return {"split": {"direction": "horizontal", "ratio": 0.5, "before": before, "after": after}}


def leaf(block_id: str) -> dict:
    return {"block_id": block_id}


@pytest.mark.parametrize(
    ("pwd", "expected"),
    [
        ("file://host.lan/Users/me/code", "/Users/me/code"),
        ("file://host.lan/Users/me/My%20Dir", "/Users/me/My Dir"),
        ("file://host.lan/tmp/%E5%9C%BA%E6%99%AF", "/tmp/场景"),
        ("/plain/path", "/plain/path"),
    ],
)
def test_pwd_to_path(pwd, expected):
    assert rex.pwd_to_path(pwd) == Path(expected)


def test_partner_is_the_pane_beside_the_tree():
    layout = {
        "windows": [window(split(leaf("t"), leaf("s")), block("t", "files"), block("s", "shell"))]
    }
    assert rex.find_partner(layout, "t") == "s"


def test_partner_when_the_tree_is_on_the_right():
    layout = {
        "windows": [window(split(leaf("s"), leaf("t")), block("t", "files"), block("s", "shell"))]
    }
    assert rex.find_partner(layout, "t") == "s"


def test_partner_skips_preview_panes_in_a_nested_split():
    layout = {
        "windows": [
            window(
                split(leaf("t"), split(leaf("p"), leaf("s"))),
                block("t", "files"),
                block("p", "preview"),
                block("s", "shell"),
            )
        ]
    }
    assert rex.find_partner(layout, "t") == "s"


def test_partner_found_in_a_later_window():
    layout = {
        "windows": [
            window(leaf("a"), block("a", "shell")),
            window(split(leaf("t"), leaf("s")), block("t", "files"), block("s", "shell")),
        ]
    }
    assert rex.find_partner(layout, "t") == "s"


def test_no_partner_for_a_tree_alone_in_its_window():
    layout = {"windows": [window(leaf("t"), block("t", "files"))]}
    assert rex.find_partner(layout, "t") is None


def test_no_partner_when_only_other_trees_remain():
    layout = {
        "windows": [window(split(leaf("t"), leaf("u")), block("t", "files"), block("u", "files"))]
    }
    assert rex.find_partner(layout, "t") is None


def test_window_block_count():
    layout = {
        "windows": [
            window(leaf("a"), block("a", "shell")),
            window(split(leaf("t"), leaf("s")), block("t", "files"), block("s", "shell")),
        ]
    }
    assert rex.window_block_count(layout, "a") == 1
    assert rex.window_block_count(layout, "s") == 2
    assert rex.window_block_count(layout, "missing") == 0


def test_resize_request_for_a_tree_on_the_left():
    assert rex.resize_request("S", "tree", "main", 13, "left") == {
        "session_id": "S",
        "before_block_id": "tree",
        "after_block_id": "main",
        "direction": "horizontal",
        "ratio": 0.13,
    }


def test_resize_request_for_a_tree_on_the_right():
    request = rex.resize_request("S", "tree", "main", 20, "right")
    assert request["before_block_id"] == "main"
    assert request["after_block_id"] == "tree"
    assert request["ratio"] == pytest.approx(0.8)


def test_current_block_needs_rex(monkeypatch):
    monkeypatch.delenv("REX_BLOCK", raising=False)
    with pytest.raises(rex.RexError):
        rex.current_block()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"id": "app:/Applications/Zed.app"}', ("app:/Applications/Zed.app", True)),
        ('{"result": {"id": "reveal"}}', ("reveal", True)),
        ('{"why": "cancelled"}', (None, True)),
        ('{"why": "timeout"}', (None, True)),
        ('{"why": "unsupported"}', (None, False)),
        ('{"why": "no_client"}', (None, False)),
        ('{"why": "failed"}', (None, False)),
        ("not json", (None, False)),
    ],
)
def test_parse_pick_response(raw, expected):
    assert rex.parse_pick_response(raw) == expected


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (
            {"name": "pwd_changed", "payload": {"pwd": "file://host/tmp/work"}},
            Path("/tmp/work"),
        ),
        (
            {
                "name": "process_changed",
                "payload": {"foreground": {"pid": 123, "name": "bash", "cwd": "/tmp/sub"}},
            },
            Path("/tmp/sub"),
        ),
        ({"name": "process_changed", "payload": {"foreground": None}}, None),
        ({"name": "pwd_changed", "payload": {}}, None),
        ({"name": "title_changed", "payload": {"title": "bash"}}, None),
    ],
)
def test_extract_event_pwd(payload, expected):
    assert rex.extract_event_pwd(payload) == expected


def test_block_pwd_falls_back_to_process_cwd(monkeypatch, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()

    def fake_run(*args, **_kw):
        if args[-1] == "pwd":
            return "{}"
        if args[-1] == "process":
            return f'{{"foreground": {{"pid": 1, "name": "bash", "cwd": "{sub}"}}}}'
        return "{}"

    monkeypatch.setattr(rex, "run", fake_run)
    assert rex.block_pwd("block:1") == sub


def test_block_pwd_prefers_pwd_over_process(monkeypatch, tmp_path):
    osc_dir = tmp_path / "osc"
    proc_dir = tmp_path / "proc"
    osc_dir.mkdir()
    proc_dir.mkdir()

    def fake_run(*args, **_kw):
        if args[-1] == "pwd":
            return f'{{"pwd": "file://host{osc_dir}"}}'
        if args[-1] == "process":
            return f'{{"foreground": {{"pid": 1, "name": "bash", "cwd": "{proc_dir}"}}}}'
        return "{}"

    monkeypatch.setattr(rex, "run", fake_run)
    assert rex.block_pwd("block:1") == osc_dir
