import json
from pathlib import Path

import pytest

from xbox_transfer import workspace as ws
from xbox_transfer.model import Fault, read, save


def change(service, slot, amount=45):
    doc = service.read_file(slot, "state.json")
    doc["text"] = json.dumps({**json.loads(doc["text"]), "coins": amount})
    service.save_file(slot, "state.json", doc)


def mutations(cloud):
    return [event for event in cloud.log if event[0] in ("put", "upload", "published")]


@pytest.mark.parametrize("bad", [[], ["doesnt-exist"], ["Slot01,savedGame"] * 2, "all", [None]])
def test_bad_selection_rejected(service, cloud, bad):
    with pytest.raises(Fault):
        service.download(service.session.token, bad)
    assert not service.session.current
    assert not mutations(cloud)


def test_download_failure_has_file_and_slot_without_half_append(service, cloud, slots):
    s = service
    s.download(s.session.token, slots[:1])
    current = s.active()
    change(s, slots[0], 200)
    old = (current / ws.INDEX).read_bytes()
    ref = cloud.manifest(slots[2]).parts[1].ref

    def fail(event, key):
        if event == "get" and key == ref:
            raise Fault("http_500", "test failure", "HTTP 500")

    cloud.hook = fail
    with pytest.raises(Fault) as caught:
        s.download(s.session.token, slots[1:3])
    assert (
        slots[2] in caught.value.detail and "2/3" in caught.value.detail and "info.txt" in caught.value.detail
    )
    assert "HTTP 500" in caught.value.detail
    assert (current / ws.INDEX).read_bytes() == old
    assert len(list((current / "slots").iterdir())) == 1
    assert json.loads(s.read_file(slots[0], "state.json")["text"])["coins"] == 200
    assert not mutations(cloud)


def test_cloud_changes_during_download(service, cloud, slots):
    def mutate(op, key):
        if op == "get":
            cloud.hook = None
            data = read(cloud.index)
            data[slots[0]]["version"] += 1
            save(cloud.index, data)

    cloud.hook = mutate
    with pytest.raises(Fault, match="下载过程中"):
        service.download(service.session.token, [slots[0]])
    assert not service.session.current
    assert not service.lib.batches(service.game)


def test_stale_plan_and_stale_editor(service, cloud, slots):
    s = service
    a = slots[0]
    s.download(s.session.token, [a])
    stale = s.read_file(a, "state.json")
    change(s, a)
    with pytest.raises(Fault, match="已变化"):
        s.save_file(a, "state.json", stale)
    p = s.preview([a])
    s.edit_path(a, "state.json").write_bytes(b'{"late":1}')
    with pytest.raises(Fault, match="预览以后"):
        s.send(p["id"], True)
    assert not mutations(cloud)
    assert not cloud.lockfile.exists()
    s.scan()
    s.download(s.session.token, [a])
    with pytest.raises(Fault, match="已变化"):
        s.save_file(a, "state.json", stale)


def test_multiple_source_files_fail_if_one_is_in_flux(service, cloud, slots):
    s = service
    a, b = slots[:2]
    s.download(s.session.token, [a, b])
    change(s, a)
    change(s, b)
    p = s.preview([a, b])
    file = s.plan[1] / s.plan[0]["changes"][b]["files"][0]["new"]
    file.write_bytes(b"changed")
    with pytest.raises(Fault, match="待发送文件"):
        s.send(p["id"], True)
    assert not mutations(cloud)


def test_version_race_releases_lock_without_commit(service, cloud, slots):
    a = slots[0]
    s = service
    s.download(s.session.token, [a])
    change(s, a)
    p = s.preview([a])
    data = read(cloud.index)
    data[a]["version"] += 1
    save(cloud.index, data)
    with pytest.raises(Fault, match="云端存档已经更新"):
        s.send(p["id"], True)
    assert not mutations(cloud)
    assert ("unlock", False) in cloud.log and not cloud.lockfile.exists()
    assert read(cloud.index) == data


def test_lost_response_after_publish_needs_check(service, cloud, slots):
    s = service
    a, b = slots[:2]
    s.download(s.session.token, [a, b])
    change(s, a)
    change(s, b)
    plan = s.preview([a, b])

    def lost(event, key):
        if event == "published" and key == a:
            raise Fault("disconnect", "disconnected")

    cloud.hook = lost
    with pytest.raises(Fault) as caught:
        s.send(plan["id"], True)
    assert caught.value.code == "uncertain"
    assert "未提交" in caught.value.detail
    assert not cloud.lockfile.exists()
    assert [k for op, k in cloud.log if op == "put"] == [a]
    assert len(s.lib.batches(s.game, kinds=["before"])) == 1
    cloud.hook = None
    cloud.log.clear()
    assert s.verify_last() == {a: "已核实", b: "未提交"}
    assert not mutations(cloud)
    with pytest.raises(Fault):
        s.send(plan["id"], True)


def test_second_write_failure_does_not_announce_success(service, cloud, slots):
    s = service
    a, b = slots[:2]
    s.download(s.session.token, [a, b])
    change(s, a)
    change(s, b)
    plan = s.preview([a, b])

    def fail(event, key):
        if event == "put" and key == b:
            raise Fault("refused", "test refusal")

    cloud.hook = fail
    with pytest.raises(Fault) as caught:
        s.send(plan["id"], True)
    assert caught.value.code == "uncertain"
    assert "已核实" in caught.value.detail
    assert s.verify_last() == {a: "已核实", b: "未写入"}
    assert not s.restore_point()
    assert not cloud.lockfile.exists()


def test_wrong_readback_not_verified(service, cloud, slots):
    a = slots[0]
    s = service
    s.download(s.session.token, [a])
    change(s, a)
    plan = s.preview([a])

    def corrupt(op, key):
        if op == "published":
            row = read(cloud.index)[key]["parts"][0]
            (cloud.home / row["atom"]).write_bytes(b"bad data")

    cloud.hook = corrupt
    with pytest.raises(Fault) as caught:
        s.send(plan["id"], True)
    assert caught.value.code == "uncertain"
    assert not s.lib.batches(s.game, kinds=["readback"])
    with pytest.raises(Fault):
        s.verify_last()
    assert not cloud.lockfile.exists()


def test_verified_write_with_unrelated_draft_conflict_keeps_original_batch(service, cloud, slots):
    s = service
    a, b = slots[:2]
    s.download(s.session.token, [a, b])
    folder = s.active()
    change(s, a)
    change(s, b, 909)

    def race(op, key):
        if op == "published":
            data = read(cloud.index)
            data[b]["version"] += 1
            save(cloud.index, data)

    cloud.hook = race
    p = s.preview([a])
    r = s.send(p["id"], True)
    assert r["warnings"] and r["verified"] and not s.lib.batches(s.game, kinds=["readback"])
    assert s.active() == folder
    assert json.loads(s.read_file(b, "state.json")["text"])["coins"] == 909


def test_release_problem_still_warns(service, cloud, slots):
    a = slots[0]
    s = service
    s.download(s.session.token, [a])
    change(s, a)

    def fail(event, key):
        if event == "unlock":
            raise Fault("release", "test unlock")

    cloud.hook = fail
    result = s.send(s.preview([a])["id"], True)
    assert result["verified"] and any("解除" in w for w in result["warnings"])


def test_local_scanner_temporary_denial_retries_only_rename(tmp_path, monkeypatch):
    src = tmp_path / "a"
    src.mkdir()
    target = tmp_path / "b"
    original = Path.rename
    attempts = []

    def pending(p, dest):
        attempts.append(p)
        if len(attempts) == 1:
            err = PermissionError("test")
            err.winerror = 5
            raise err
        return original(p, dest)

    monkeypatch.setattr(Path, "rename", pending)
    ws.rename_staged(src, target)
    assert target.is_dir() and len(attempts) == 2
