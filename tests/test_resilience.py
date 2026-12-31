from dataclasses import replace

import pytest

from tests.storage import SimCloud, demo_games
from xbox_transfer import workspace as ws
from xbox_transfer.gateway import pages
from xbox_transfer.model import Fault, Game


def demo_batch(app):
    s = app._state
    g = next(iter(s.games))
    app.run("select", dict(key=g))
    app.run("scan", dict(game=g))
    name = s.session.slots[0]["id"]
    app.run("download", dict(token=s.session.token, game=g, names=[name]))
    return s, g, name


def test_inbox_does_not_rehash_active_files(app, monkeypatch):
    s, g, name = demo_batch(app)
    count = []
    full = ws.file_sha

    def measure(path):
        count.append(path)
        return full(path)

    monkeypatch.setattr(ws, "file_sha", measure)
    for op in ("seen", "seenQueue", "preferences"):
        output = app.run(op, dict(seqs=[], name="language", value="de"))
        assert output["ok"]
    assert not count
    s.edit_path(name, "state.json").write_bytes(b"new")
    assert app.run("state")["state"]["round"]["active"]["slots"][0]["changed"]
    assert len(count) == 3
    count.clear()
    out = app.run("preview", dict(game=g, batch=s.session.current, names=[name]))
    assert out["ok"] and len(count) >= 6


def test_ui_refresh_error_does_not_repeat_a_completed_upload(app, monkeypatch):
    s, g, name = demo_batch(app)
    cloud = SimCloud(s.game, s.data / "simulation")
    s.backend = lambda g: cloud
    s.edit_path(name, "state.json").write_bytes(b"version 2")
    token = s.preview([name])["id"]

    def failed(**_):
        raise OSError("status")

    with monkeypatch.context() as m:
        m.setattr(s, "public", failed)
        out = app.run("send", dict(game=g, batch=s.session.current, token=token, confirmed=True))
    assert out["ok"] and out["value"]["verified"] and out["displayFault"]["code"] == "display"
    assert app.run("state")["state"]["notifications"][0]["status"] == "warning"
    assert [k for op, k in cloud.log if op == "put"] == [name]


def test_ui_reauth_on_expired_profile_blocks_followup(app):
    s = app._state
    s.set_mode("xbox")
    game = replace(demo_games()[0], env="xbox")
    s.receive(game.user, "Example", [game])
    s.open_game(game.key)
    calls = []

    def lost(g):
        calls.append(g.key)
        raise Fault("http_401", "profile refused")

    s.backend = lost
    result = app.run("scan", dict(game=game.key))
    assert not result["ok"] and not result["state"]["verified"]
    assert result["notice"]["status"] == "error"
    assert not app.run("scan", dict(game=game.key))["ok"]
    assert calls == [game.key]


def test_current_scan_count_distinguished_from_known_titles(app):
    s = app._state
    s.receive(s.user, s.alias, demo_games()[:2])
    assert s.last_seen == 2 and len(s.public()["games"]) == 16


@pytest.mark.parametrize("fault", [42, "broken", ["token"]])
def test_invalid_paging_does_not_raise_attribute_error(fault):
    with pytest.raises(Fault) as err:
        list(pages(lambda _: {"pagingInfo": fault}))
    assert err.value.code == "reply"


def test_partial_metadata_with_invalid_optional_fields():
    game = Game.titlehub(
        {
            "titleId": "104",
            "images": [{"type": [], "url": "broken"}],
            "detail": {"availabilities": True, "genres": 7},
        },
        "1000",
    )
    assert game.title == "104" and not game.ready and not game.picture


def test_changed_staging_file_at_first_upload_is_never_published(service, cloud, slots):
    s = service
    s.download(s.session.token, slots[:1])
    s.edit_path(slots[0], "info.txt").write_bytes(b"abc")
    pending = s.preview(slots[:1])
    folder = s.plan[1]

    def changed(op, key):
        if op == "upload":
            (folder / key).write_bytes(b"xyz")

    cloud.hook = changed
    with pytest.raises(Fault) as problem:
        s.send(pending["id"], True)
    assert problem.value.code == "tamper"
    assert not any(op == "put" for op, _ in cloud.log)
    assert not cloud.lock


def test_sources_reject_slot_from_another_batch(service, slots):
    s = service
    s.download(s.session.token, slots[:2])
    root = s.active()
    rows = s.sources.downloaded(root, ws.load(root, s.game, full=True))
    s.scan()
    s.download(s.session.token, slots[2:3])
    with pytest.raises(Fault) as err:
        s.prepare_place(slots[2], "state.json", rows[0]["key"])
    assert err.value.code == "batch"


@pytest.mark.parametrize(
    ("key", "label"),
    [
        ("SARC0000,savedGame", "手动存档 1"),
        ("SARC0014,savedGame", "手动存档 15"),
        ("SARC0015,savedGame", "自动存档"),
        ("SARC0016,savedGame", "Cloud"),
        ("SARC0015,binary", "Cloud"),
        ("wrong,savedGame", "Cloud"),
    ],
)
def test_slot_labels_require_known_title_and_pfn(key, label):
    title = replace(
        demo_games()[0], env="xbox", title="2035456122", pfn="RockstarGamesInc.28872443D20A7_k2ss7vbb13xte"
    )
    item = dict(fileName=key, displayName="Cloud")
    result = ws.info(item, title)
    assert result["id"] == key and result["label"] == label
    assert ws.info(item, replace(title, title="123"))["label"] == "Cloud"
    assert ws.info(item, replace(title, env="demo"))["label"] == "Cloud"
    assert ws.info(item, replace(title, pfn="test_demo"))["label"] == "Cloud"


def test_missing_file_names_slot_in_view_and_diagnostics(app):
    s, g, name = demo_batch(app)
    s.edit_path(name, "info.txt").unlink()
    err = app.run("read", dict(game=g, batch=s.session.current, container=name, name="info.txt"))
    assert not err["ok"] and err["error"]["code"] == "incomplete"
    assert name in err["state"]["round"]["warning"]
    assert "info.txt" in err["state"]["notifications"][0]["diagnostics"]
    assert not s.lib.get("last:" + g)
