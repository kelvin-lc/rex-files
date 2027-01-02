import pytest

from rex_files import rex
from rex_files.rex import OLD_PREVIEW_LABEL, OLD_TREE_LABEL
from rex_files.rex import PREVIEW_LABEL as PREVIEW
from rex_files.rex import TREE_LABEL as TREE


def block(block_id: str, label: str) -> dict:
    return {"block_id": block_id, "label": label}


def window(layout: dict, *blocks: dict) -> dict:
    return {"window_id": "window:1", "layers": [{"layout": layout, "blocks": list(blocks)}]}


def split(before: dict, after: dict) -> dict:
    return {"split": {"direction": "horizontal", "ratio": 0.5, "before": before, "after": after}}


def leaf(block_id: str) -> dict:
    return {"block_id": block_id}


def test_partner_is_the_pane_beside_the_tree():
    layout = {
        "windows": [window(split(leaf("t"), leaf("s")), block("t", TREE), block("s", "shell"))]
    }
    assert rex.find_partner(layout, "t") == "s"


def test_partner_when_the_tree_is_on_the_right():
    layout = {
        "windows": [window(split(leaf("s"), leaf("t")), block("t", TREE), block("s", "shell"))]
    }
    assert rex.find_partner(layout, "t") == "s"


def test_partner_skips_preview_panes_in_a_nested_split():
    layout = {
        "windows": [
            window(
                split(leaf("t"), split(leaf("p"), leaf("s"))),
                block("t", TREE),
                block("p", PREVIEW),
                block("s", "shell"),
            )
        ]
    }
    assert rex.find_partner(layout, "t") == "s"


def test_partner_beside_panes_with_the_old_labels():
    def partner(label: str, *others: dict) -> str | None:
        rest = leaf("a") if len(others) == 1 else split(leaf("a"), leaf("b"))
        panes = window(split(leaf("t"), rest), block("t", label), *others)
        return rex.find_partner({"windows": [panes]}, "t")

    old_preview, shell = block("a", OLD_PREVIEW_LABEL), block("b", "shell")
    assert partner(OLD_TREE_LABEL, old_preview, shell) == "b"
    assert partner(TREE, old_preview) == "a"  # a pane someone called "preview"
    assert partner(TREE, block("a", OLD_TREE_LABEL)) is None


def test_partner_found_in_a_later_window():
    layout = {
        "windows": [
            window(leaf("a"), block("a", "shell")),
            window(split(leaf("t"), leaf("s")), block("t", TREE), block("s", "shell")),
        ]
    }
    assert rex.find_partner(layout, "t") == "s"


def test_no_partner_for_a_tree_alone_in_its_window():
    layout = {"windows": [window(leaf("t"), block("t", TREE))]}
    assert rex.find_partner(layout, "t") is None


def test_no_partner_when_only_other_trees_remain():
    layout = {"windows": [window(split(leaf("t"), leaf("u")), block("t", TREE), block("u", TREE))]}
    assert rex.find_partner(layout, "t") is None


def test_window_block_count():
    layout = {
        "windows": [
            window(leaf("a"), block("a", "shell")),
            window(split(leaf("t"), leaf("s")), block("t", TREE), block("s", "shell")),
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


@pytest.mark.parametrize("output", ["{}", '{"session_id": null}', '{"session_id": ""}', "not json"])
def test_session_id_raises_rex_error_when_missing_or_invalid(monkeypatch, output):
    monkeypatch.setattr(rex, "run", lambda *_args, **_kw: output)
    with pytest.raises(rex.RexError):
        rex.session_id()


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
    ("output", "expected"), [('{"pwd": "/a"}', {"pwd": "/a"}), ("", {}), ("[]", {})]
)
def test_block_call_returns_an_object_whatever_rex_prints(monkeypatch, output, expected):
    monkeypatch.setattr(rex, "run", lambda *_args, **_kw: output)
    assert rex.block_call("block:1", "pwd") == expected
