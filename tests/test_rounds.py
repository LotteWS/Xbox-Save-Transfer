from __future__ import annotations

import json
from dataclasses import replace

import pytest

from tests.storage import Service
from xbox_transfer import workspace as ws
from xbox_transfer.model import Fault, Game, read, sha


def set_coins(s, slot, value):
    doc = s.read_file(slot, "state.json")
    doc["text"] = json.dumps({**json.loads(doc["text"]), "coins": value}, ensure_ascii=False)
    s.save_file(slot, "state.json", doc)


def coins(s, slot):
    return json.loads(s.read_file(slot, "state.json")["text"])["coins"]


def hashes(c):
    return {k: {part.name: sha(c.content(part)) for part in c.manifest(k).parts} for k in c.entries()}


def actions(c, what):
    return [k for action, k in c.log if action == what]


def test_append_only_new_and_keep_draft(service, slots, cloud):
    s = service
    assert len(slots) == 10
    assert not s.previous()
    a, b, c = slots[:3]
    s.download(s.session.token, [a, b])
    root = s.active()
    assert len(actions(cloud, "get")) == 6
    set_coins(s, a, 3007)
    cloud.log.clear()
    s.download(s.session.token, [a, c])
    assert s.active() == root and coins(s, a) == 3007
    assert len(actions(cloud, "get")) == 3
    assert set(actions(cloud, "manifest")) == {c}
    with pytest.raises(Fault, match="已下载"):
        s.download(s.session.token, [a, b, c])
    s.download(s.session.token, slots[3:])
    info = s.public()["round"]
    assert len(info["current"]["slots"]) == 10
    assert s.active() == root
    assert coins(s, a) == 3007


def test_refresh_previous_is_independent_and_old_list_expires(service, slots):
    s = service
    token = s.session.token
    s.download(token, slots[:3])
    first = s.active()
    s.backup()
    s.scan()
    assert not s.session.current
    assert s.previous()["uid"] == first.name
    with pytest.raises(Fault, match="失效"):
        s.download(token, [slots[3]])
    s.download(s.session.token, [slots[3]])
    now = s.active()
    assert now != first
    s.view(first.name)
    set_coins(s, slots[0], 8888)
    assert s.active() == first and s.session.current == now.name
    s.view("")
    assert s.active() == now and coins(s, slots[3]) == 1240
    assert {x["id"] for x in s.public()["round"]["current"]["slots"]} == {slots[3]}


def test_backup_scope_survives_rename_and_drive_change(service, slots, tmp_path):
    s = service
    g = s.game
    s.download(s.session.token, [slots[0]])
    root = s.active()
    zip_path = tmp_path / "one.zip"
    s.export(zip_path)
    s.set_root(tmp_path / "new-root")
    s.download(s.session.token, [slots[1]])
    assert s.active() == root
    copy = s.backup()
    assert copy.is_relative_to(s.root) and not root.is_relative_to(s.root)
    s.open_game(list(s.games)[1])
    s.scan()
    assert not s.previous() and not s.lib.batches(s.game)
    s.download(s.session.token, slots[:2])
    assert s.active() != root and s.active() != copy
    with pytest.raises(Fault):
        s.view(root.name)
    with pytest.raises(Fault):
        s.import_archive(zip_path)
    s.open_game(g.key)
    s.receive(g.user, "D", [replace(g, name="Renamed", picture="https://example.invalid/fake")])
    assert s.active() == root
    assert s.base == copy.parent.parent
    s.demo("3333")
    assert not s.selected
    s.open_game(next(iter(s.games)))
    s.scan()
    assert not s.previous() and s.game.key != g.key
    with pytest.raises(Fault):
        s.view(root.name)
    with pytest.raises(Fault):
        s.import_archive(zip_path)
    assert s.lib.execute("SELECT COUNT(*) FROM sightings WHERE game=?", (g.key,))[0][0] == 2
    s.demo()
    s.open_game(g.key)
    assert s.previous()["uid"] == root.name


def test_game_identity_covers_and_snapshots(service, slots):
    s = service
    g = s.game
    assert g.key == replace(g, name="Renamed", pfn=g.pfn.upper(), scid=g.scid.upper()).key
    for obj in (
        replace(g, title="7"),
        replace(g, user="8"),
        replace(g, env="xbox"),
        replace(g, scid=""),
        replace(g, pfn=""),
    ):
        assert obj.key != g.key
    s.download(s.session.token, slots[:1])
    info = read(s.active() / ws.INDEX)["game"]
    assert set(info) == {"env", "user", "title", "scid", "pfn", "name"}
    assert Game.parse(info).key == g.key


def test_preview_cancel_send_readback_and_undo(service, slots, cloud):
    s = service
    original = hashes(cloud)
    assert len(original) == 10 and sum(map(len, original.values())) == 30
    s.download(s.session.token, slots[:3])
    initial = s.active()
    with pytest.raises(Fault, match="没有需要发送"):
        s.preview(slots[:3])
    set_coins(s, slots[1], 6777)
    plan = s.preview(slots[:3])
    assert len(plan["containers"]) == 1
    assert plan["containers"][0]["name"] == slots[1]
    assert len(plan["containers"][0]["files"]) == 1
    directory = s.plan[1]
    with pytest.raises(Fault):
        s.send(plan["id"], False)
    with pytest.raises(Fault):
        s.send(plan["id"], 1)
    s.cancel_preview()
    assert not directory.exists()
    with pytest.raises(Fault):
        s.send(plan["id"], True)
    assert not actions(cloud, "put")
    plan = s.preview(slots[:3])
    cloud.log.clear()
    result = s.send(plan["id"], True)
    assert result["verified"] and result["written"] == [slots[1]]
    assert actions(cloud, "put") == [slots[1]] and len(actions(cloud, "upload")) == 1
    assert set(actions(cloud, "manifest")) == set(slots[:3])
    assert s.verify_last() == {slots[1]: "已核实"}
    assert s.active() != initial
    assert set(ws.load(s.active(), s.game)["slots"]) == set(slots[:3])
    assert coins(s, slots[1]) == 6777
    assert len(s.lib.batches(s.game, kinds=["before"])) == 1
    assert s.lib.batches(s.game, kinds=["before"])[0]["count"] == 1
    assert s.public()["round"]["restore"]
    with pytest.raises(Fault):
        s.send(plan["id"], True)
    s.preview([], "undo")
    s.cancel_preview()
    assert coins(s, slots[1]) == 6777
    cloud.log.clear()
    restore = s.preview([], "undo")
    assert s.send(restore["id"], True)["restored"]
    assert actions(cloud, "put") == [slots[1]]
    assert original == hashes(cloud)
    assert read(cloud.index)[slots[1]]["version"] == 3
    assert not s.public()["round"]["restore"]
    s.scan()
    assert s.previous()["kind"] == "restored"


def test_unsent_edits_survive_single_upload(service, slots):
    s = service
    s.download(s.session.token, slots[:2])
    set_coins(s, slots[0], 100)
    set_coins(s, slots[1], 200)
    p = s.preview(slots[:1])
    assert s.send(p["id"], True)["warnings"] == []
    assert read(s.active() / ws.INDEX)["kind"] == "readback"
    assert coins(s, slots[0]) == 100
    assert coins(s, slots[1]) == 200
    assert [x["id"] for x in s.public()["round"]["active"]["slots"] if x["changed"]] == [slots[1]]


def test_undo_persists_after_restart(tmp_path):
    s = Service(tmp_path, "demo")
    k = next(iter(s.games))
    s.open_game(k)
    s.scan()
    a = s.session.slots[0]["id"]
    s.download(s.session.token, [a])
    set_coins(s, a, 19)
    s.send(s.preview([a])["id"], True)
    uid = s.session.current
    s.close()
    s = Service(tmp_path, "demo")
    try:
        s.open_game(k)
        s.view(uid)
        assert s.restore_point()
        assert s.send(s.preview([], "undo")["id"], True)["restored"]
        assert coins(s, a) == 1210
    finally:
        s.close()


def test_manual_backup_keeps_edited_state(service, slots):
    s = service
    a = slots[0]
    s.download(s.session.token, [a])
    set_coins(s, a, 892)
    backup = s.backup()
    s.replace_file(a, "state.json", None)
    p = s.preview([a], "restore", backup.name)
    s.send(p["id"], True)
    assert coins(s, a) == 892
    assert len(s.lib.batches(s.game, kinds=["draft"])) == 1
