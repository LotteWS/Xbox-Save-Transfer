from __future__ import annotations

import json
import re
from contextlib import nullcontext
from dataclasses import replace
from types import SimpleNamespace

from tests.storage import Service, demo_games
from xbox_transfer import __version__
from xbox_transfer.desktop import Desktop, document
from xbox_transfer.languages import LANGUAGES, SOURCE
from xbox_transfer.model import Fault, file_sha


def test_profile_is_not_a_library_fetch_and_does_not_leak_an_avatar(tmp_path, monkeypatch):
    app = Desktop(tmp_path, "xbox")
    profile = SimpleNamespace(user="3456", name="Player", picture="https://images.xbox.com/gamer.png")
    game = replace(demo_games(profile.user)[0], env="xbox")
    calls = []
    monkeypatch.setattr("xbox_transfer.gateway.Pipe.connect", lambda: nullcontext(profile))
    monkeypatch.setattr("xbox_transfer.service.history", lambda p: calls.append(p.user) or [game])
    monkeypatch.setattr(app._covers, "avatar", lambda user, url: "avatar" if url else "")
    try:
        assert app.run("state")["state"]["version"] == __version__ == "Mark 3"
        state = app.run("profile", {"startup": True})["state"]
        assert state["avatar"] == "avatar" and state["verified"]
        assert not calls and not state["acquired"] and not state["acquiredKeys"]
        assert not app._state.lib.execute("SELECT * FROM scans")
        items = app.run("connect")["state"]
        assert calls == ["3456"] and items["acquiredKeys"] == [game.key]
        app.run("select", {"key": game.key})
        profile.user, profile.picture = "6745", ""
        switched = app.run("profile")["state"]
        assert switched["verified"] and not switched["avatar"]
        assert not switched["activeKey"] and not switched["games"] and not switched["acquired"]
        assert not app.run("mode", {"mode": "demo"})["ok"]
        profile.user = "3456"
        assert app.run("profile")["state"]["acquiredKeys"] == [game.key]
        assert calls == ["3456"]
    finally:
        app._close()


def test_repeated_refresh_replaces_resources_and_keeps_save_bytes(service, slots):
    s = service
    s.download(s.session.token, slots[:1])
    backup = s.backup()
    before = {f: file_sha(f) for f in backup.rglob("*") if f.is_file()}
    games = list(s.games.values())
    for i in range(30):
        games[0] = replace(games[0], synopsis=f"long description {i}", picture=f"https://images.xbox.com/{i}")
        s.receive(s.user, s.alias, games)
        s.lib.notify(s.env, s.user, "", "connect", "success", "OK", "", "")
    assert len(s.lib.execute("SELECT * FROM scans")) == 1
    assert len(s.lib.execute("SELECT * FROM sightings")) == len(games)
    assert len(s.lib.execute("SELECT * FROM messages")) == 1
    assert all("picture" not in json.loads(r["info"]) for r in s.lib.execute("SELECT info FROM sightings"))
    assert s.game.synopsis == "long description 29"
    assert before and all(file_sha(f) == digest for f, digest in before.items())
    assert len(s.public()["backupItems"]) == 2
    s.receive(s.user, s.alias, games[1:])
    assert s.game.key not in s.public()["acquiredKeys"] and s.game.key in s.games
    assert s.lib.find(s.game, backup.name) == backup


def test_cloud_count_is_independent_of_picker_and_discards_old_results(service):
    s = service
    game, other = list(s.games.values())[:2]
    first = s.session
    other_id = other.key
    req = s.count_request
    assert s.count_game(other_id, req)["cloudCount"] == 10
    assert s.session is first and s.game.key == game.key
    assert not s.count_game("missing", req)
    assert not s.count_game(other_id, "invalid")
    s.backend = lambda g: SimpleNamespace(game=g, entries=lambda: {}, close=lambda: None)
    assert s.count_game(other_id, req)["cloudCount"] == 0

    def fail():
        raise Fault("http_503", "unavailable")

    s.backend = lambda g: SimpleNamespace(game=g, entries=fail, close=lambda: None)
    result = s.count_game(other_id, req)
    assert result["cloudCount"] is None and result["cloudError"] == "http_503"
    assert s.session is first and not s.public()["events"]
    s.backend = lambda g: SimpleNamespace(game=g, entries=lambda: s.demo("6700") or {}, close=lambda: None)
    assert s.count_game(other_id, req) is None
    assert s.user == "6700" and other_id not in s.games
    assert not s.count_game(other_id, req)


def test_home_state_survives_restart_without_inventing_activity(service, slots):
    s = service
    assert not any(g.get("historyAction") for g in s.public()["games"])
    s.download(s.session.token, slots[:2])
    uid = s.session.current
    doc = s.read_file(slots[0], "state.json")
    s.save_file(slots[0], "state.json", doc)
    key = s.game.key
    other = list(s.games.values())[1]
    for _ in range(185):
        s.lib.event(other, "手动备份")
    s.lib.event(s.game, "发送存档", "待核对")
    s.lib.event(s.game, "发送存档", "未完成")
    assert len(s.public()["events"]) == 180
    again = Service(s.data, "demo")
    try:
        state = again.public()
        g = next(g for g in state["games"] if g["key"] == key)
        assert g["historyAction"] == "save" and g["operationUid"] == uid and g["downloadDate"]
        assert not g.get("uploadDate")
        again.open_game(key)
        again.view(uid)
        assert again.public()["round"]["active"]["uid"] == uid
        again.lib.event(again.game, "发送存档", "已验证")
        g = next(g for g in again.public()["games"] if g["key"] == key)
        assert g["historyAction"] == "upload" and g["uploadDate"]
        again.demo("4671")
        assert not again.public()["backupItems"]
        assert not any(g.get("historyAction") for g in again.public()["games"])
    finally:
        again.close()


def test_no_obsolete_labels_and_all_languages_have_the_new_controls(app):
    labels = json.loads(SOURCE.read_text("utf8"))
    used = set(re.findall(r'tr\(\s*"([^"]*)"', document()))
    assert used and not used - labels.keys()
    assert [k for k, _ in LANGUAGES] == ["zh-CN", "de", "en"]
    for zh, values in labels.items():
        assert len(values) == 2
        for value in values:
            assert value and not re.search("[一-鿿]", value)
            assert sorted(re.findall(r"\{\d+\}", zh)) == sorted(re.findall(r"\{\d+\}", value))
    for term in (
        "最近使用",
        "继续游玩",
        "我的游戏",
        "稍后处理",
        "精选游戏",
        "收藏",
        "全部备份",
        "进入离线模拟",
    ):
        assert term not in document() and all(term not in k for k in labels)
    s = app._state
    s.lib.notify(s.env, s.user, "", "tag", "success", "", "已收藏", "已收藏")
    for code, expected in (
        ("zh-CN", "已加入待办清单"),
        ("en", "Added to to-do list"),
        ("de", "Zur Aufgabenliste hinzugefügt"),
    ):
        out = app.run("preferences", {"name": "language", "value": code})
        assert out["state"]["notifications"][0]["body"] == expected
        assert out["state"]["notifications"][0]["diagnostics"] == expected
