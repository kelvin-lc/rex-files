import json

from rex_files.doctor import format_report, run_checks


def test_doctor_all_ok_on_macos(tmp_path):
    (tmp_path / ".zshrc").write_text('[[ -n $REX_BLOCK ]] && eval "$(rex-files init zsh)"\n')

    def fake_rex(*args: str) -> str:
        if args[:1] == ("whoami",):
            return json.dumps({"rex_version": "1.0.1", "api_revision": 31})
        if args[:1] == ("actions",):
            return "rex_files_pick   Rex Files: Choose Action"
        return ""

    installed = {"Typora": "/Applications/Typora.app", "Zed": "/Applications/Zed.app"}
    checks = run_checks(
        env={"REX_BLOCK": "block:123"},
        platform="darwin",
        home=tmp_path,
        which=lambda name: (
            f"/usr/bin/{name}" if name in {"rex", "bat", "glow", "qlmanage"} else None
        ),
        rex_run=fake_rex,
        resolve_app=installed.get,
    )
    assert all(c.status == "ok" for c in checks)
    payload = json.loads(format_report(checks, as_json=True, platform="darwin"))
    assert payload["ok"] is True
    assert len(payload["checks"]) == 6


def test_doctor_reports_fail_when_rex_missing(tmp_path):
    checks = run_checks(
        env={},
        platform="linux",
        home=tmp_path,
        which=lambda _name: None,
        resolve_app=lambda _name: None,
    )
    by_name = {c.name: c for c in checks}
    assert by_name["rex"].status == "fail"
    assert by_name["pane"].status == "warn"
    assert by_name["zsh"].status == "warn"
    assert by_name["picker"].status == "warn"
    assert by_name["preview"].status == "warn"
    assert "apps" not in by_name
    payload = json.loads(format_report(checks, as_json=True, platform="linux"))
    assert payload["ok"] is False


def test_doctor_detects_unreloaded_init_lua(tmp_path):
    init_lua = tmp_path / ".config" / "rex" / "init.lua"
    init_lua.parent.mkdir(parents=True)
    init_lua.write_text('rex.action{ name = "rex_files_pick" }\n')

    def fake_rex(*args: str) -> str:
        if args[:1] == ("whoami",):
            return json.dumps({"rex_version": "1.0.1", "api_revision": 31})
        if args[:1] == ("actions",):
            return "pane.split"
        return ""

    checks = run_checks(
        env={"REX_BLOCK": "block:1"},
        platform="linux",
        home=tmp_path,
        which=lambda name: "/usr/bin/rex" if name == "rex" else None,
        rex_run=fake_rex,
        resolve_app=lambda _name: None,
    )
    picker = next(c for c in checks if c.name == "picker")
    assert picker.status == "warn"
    assert picker.hint and "rex config reload" in picker.hint


def test_doctor_supports_bash_and_batcat_on_linux(tmp_path):
    (tmp_path / ".bashrc").write_text('[[ -n $REX_BLOCK ]] && eval "$(rex-files init bash)"\n')

    def fake_rex(*args: str) -> str:
        if args[:1] == ("whoami",):
            return json.dumps({"rex_version": "1.0.1", "api_revision": 31})
        if args[:1] == ("actions",):
            return "rex_files_pick"
        return ""

    checks = run_checks(
        env={"REX_BLOCK": "block:1", "SHELL": "/bin/bash"},
        platform="linux",
        home=tmp_path,
        which=lambda name: f"/usr/bin/{name}" if name in {"rex", "batcat"} else None,
        rex_run=fake_rex,
        resolve_app=lambda _name: None,
    )
    by_name = {c.name: c for c in checks}
    assert by_name["bash"].status == "ok"
    assert "~/.bashrc" in by_name["bash"].detail
    assert by_name["preview"].status == "ok"
    assert by_name["preview"].detail == "batcat"


def test_doctor_linux_hints_do_not_suggest_brew(tmp_path):
    checks = run_checks(
        env={"SHELL": "/bin/bash"},
        platform="linux",
        home=tmp_path,
        which=lambda _name: None,
        resolve_app=lambda _name: None,
    )
    by_name = {c.name: c for c in checks}
    assert by_name["bash"].status == "warn"
    assert "init bash" in (by_name["bash"].hint or "")
    assert "brew" not in (by_name["preview"].hint or "")
    assert "batcat" in (by_name["preview"].hint or "")


def test_doctor_detects_active_pane_integration_without_rc_file(tmp_path):
    checks = run_checks(
        env={"REX_BLOCK": "block:1", "_REX_FILES_PANE": "block:1", "SHELL": "/bin/zsh"},
        platform="darwin",
        home=tmp_path,
        which=lambda _name: None,
        resolve_app=lambda _name: None,
    )
    by_name = {c.name: c for c in checks}
    assert by_name["zsh"].status == "ok"
    assert "active in this pane" in by_name["zsh"].detail


def test_doctor_empty_xdg_config_home_falls_back_to_dot_config(tmp_path):
    init_lua = tmp_path / ".config" / "rex" / "init.lua"
    init_lua.parent.mkdir(parents=True)
    init_lua.write_text('rex.action{ name = "rex_files_pick" }\n')

    checks = run_checks(
        env={"XDG_CONFIG_HOME": ""},
        platform="linux",
        home=tmp_path,
        which=lambda _name: None,
        resolve_app=lambda _name: None,
    )
    picker = next(c for c in checks if c.name == "picker")
    assert picker.status == "ok"
    assert str(init_lua) in picker.detail
