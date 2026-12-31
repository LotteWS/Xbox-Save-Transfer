import sys
from types import SimpleNamespace

import pytest

from tests.storage import Desktop
from xbox_transfer.languages import Languages
from xbox_transfer.model import Fault
from xbox_transfer.notices import redacted
from xbox_transfer.presentation import Text


def select(app):
    k = next(iter(app._state.games))
    assert app.run("select", dict(key=k))["ok"]
    return k


def test_notices_account_restart_and_read_all(tmp_path):
    app = Desktop(tmp_path, "demo")
    key = select(app)
    ok = app.run("scan", dict(game=key))
    assert ok["notice"]["status"] == "success" and "10" in ok["notice"]["body"]
    bad = app.run("view", dict(game=key, uid="missing"))
    assert not bad["ok"]
    assert bad["notice"]["status"] == "error"
    app._close()
    app = Desktop(tmp_path, "demo")
    try:
        messages = app.run("state")["state"]["notifications"]
        assert len(messages) == 2 and all(item["unread"] for item in messages)
        assert all(x["game"] == key for x in messages)
        app.run("seen", dict(seq=bad["notice"]["seq"]))
        messages = app.run("state")["state"]["notifications"]
        assert not messages[0]["unread"] and messages[1]["unread"]
        app._state.demo("8888")
        assert not app.run("state")["state"]["notifications"]
        app._state.demo()
        assert not any(n["unread"] for n in app.run("seen")["state"]["notifications"])
    finally:
        app._close()


def test_local_operations_not_attributed_to_last_game(app, monkeypatch):
    select(app)
    opened = []
    monkeypatch.setattr("xbox_transfer.languages.open_editor", opened.append)
    first = app.run("languageTemplate")
    assert first["ok"] and len(opened) == 1
    assert not first["state"]["notifications"][0]["game"]
    assert "Cloud Trails" not in first["notice"]["body"]
    monkeypatch.setattr(app, "_pick", lambda *args, **kwargs: None)
    for op in ["chooseSource", "metadata", "root"]:
        assert app.run(op, dict(kind="file")).get("notice") is None


def test_diagnostics_no_credentials_or_paths(app, monkeypatch):
    key = select(app)
    sample = "HTTP 500\nAuthorization: Bearer secret1\nCookie: session=secret2; test=secret3\nXBL3.0 x=1;secret4\nhttps://demo.invalid?sig=secret5\nC:\\test\\secret6\n\\\\machine\\folder\\secret7\nxuid=123456789\nsignature=secret8"
    assert "secret" not in redacted(sample, app._state)

    def fail():
        raise Fault("http_500", "Xbox request", sample)

    monkeypatch.setattr(app._state, "scan", fail)
    out = app.run("scan", dict(game=key))
    item = out["state"]["notifications"][0]
    assert "HTTP 500" in item["diagnostics"] and "secret" not in item["diagnostics"]
    assert "123456789" not in item["diagnostics"]
    copied = []
    fake = SimpleNamespace(
        OpenClipboard=lambda: None,
        CloseClipboard=lambda: None,
        EmptyClipboard=lambda: None,
        SetClipboardText=lambda v, t: copied.append(v),
        CF_UNICODETEXT=13,
    )
    monkeypatch.setitem(sys.modules, "win32clipboard", fake)
    assert app.run("copyNotice", dict(seq=item["seq"]))["ok"]
    assert copied == [item["diagnostics"]]


def test_notifications_when_toasts_off(app):
    k = select(app)
    app.run("preferences", dict(name="notifications", value=False))
    assert app.run("scan", dict(game=k))["state"]["notifications"][0]["unread"]


def test_pending_write_distinct_from_complete(app, monkeypatch):
    k = select(app)

    def unknown(*args):
        raise Fault("uncertain", "unconfirmed", "file A · unknown\nfile B · not sent")

    monkeypatch.setattr(app._state, "send", unknown)
    result = app.run("send", dict(game=k, batch="", confirmed=True, token="demo"))
    assert not result["ok"] and result["notice"]["status"] == "warning"
    assert "not sent" in result["state"]["notifications"][0]["diagnostics"]


def test_template_appears_on_restart_and_only_after_edit(tmp_path):
    root = tmp_path / "with spaces" / "语言"
    lang = Languages(root)
    assert list(lang.entries) == ["zh-CN", "de", "en"]
    opened = []
    file = lang.template(opened.append)
    assert opened == [file] and file.parent == root.resolve()
    first = file.read_text("utf8").splitlines()[0]
    assert first.startswith("//") and str(root.resolve()) in first
    assert len(Languages(root).entries) == 3
    file.write_text(file.read_text("utf8").replace('"主页": "主页"', '"主页": "Custom home"'), "utf-8-sig")
    assert len(lang.entries) == 3
    loaded = Languages(root)
    assert len(loaded.entries) == 4
    loaded.choose("file:" + file.name)
    assert Text(loaded).get("主页") == "Custom home"


@pytest.mark.parametrize(
    "data",
    [
        "{}",
        "xxx",
        '{"name":"X","strings":{"主页":"<b>bad</b>"}}',
        '{"name":"X","strings":{"列出 {0} 个容器。":"No variables"}}',
        '{"name":"X","strings":[]}',
    ],
)
def test_invalid_custom_does_not_block_startup(tmp_path, data):
    (tmp_path / "invalid.jsonc").write_text(data, "utf8")
    lang = Languages(tmp_path)
    assert len(lang.entries) == 3 and len(lang.problems) == 1


def test_locale_switch_does_not_touch_session_or_user_content(app):
    k = select(app)
    r = app.run("scan", dict(game=k))
    token = r["state"]["round"]["token"]
    first = r["state"]["round"]["slots"][0]
    for code, home, label in [
        ("de", "Startseite", "Spielstand 01"),
        ("en", "Home", "Save 01"),
        ("zh-CN", "主页", "存档 01"),
    ]:
        res = app.run("preferences", dict(name="language", value=code))
        assert res["strings"].get("主页", "主页") == home
        assert res["state"]["round"]["token"] == token
        assert res["state"]["round"]["slots"][0]["label"] == label
        assert app._state.session.slots[0]["label"] == "存档 01"
        assert res["state"]["round"]["slots"][0]["id"] == first["id"]
        assert "10" in res["state"]["notifications"][0]["body"]
    assert len(app._state.languages.default) > 700


def test_numerical_message_matches_specific_form_first(app):
    languages = app._state.languages
    languages.choose("en")
    view = Text(languages)
    assert (
        view.render("本次请求 1 个，当前批次共 1 个容器。")
        == "Requested 1. The active batch contains 1 container."
    )
    assert (
        view.render("本次请求 1 个，当前批次共 2 个容器。")
        == "Requested 1. The active batch contains 2 containers."
    )
    assert view.render("列出 1 个容器。") == "Listed 1 container."
    assert view.render("列出 4 个容器。") == "Listed 4 containers."
