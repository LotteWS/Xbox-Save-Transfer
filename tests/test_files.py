from __future__ import annotations

import json
import stat
import zipfile

import pytest

from xbox_transfer import local
from xbox_transfer import workspace as ws
from xbox_transfer.model import Fault


def archive(path, pairs, method=zipfile.ZIP_DEFLATED):
    with zipfile.ZipFile(path, "w", method) as z:
        for name, value in pairs:
            z.writestr(name, value)
    return path


@pytest.mark.parametrize(
    "data,fmt",
    [
        (b"\xef\xbb\xbfabc\n", "text"),
        (b"line 1\r\nline 2\r\n", "crlf"),
        (b"a\rb", "hex"),
        (b"a\nb\r\nc", "hex"),
        (b"\x00", "hex"),
        (b"\xff\x00\x84", "hex"),
        (b"", "text"),
        ("示例\n".encode(), "text"),
    ],
)
def test_editor_roundtrip(data, fmt):
    doc = local.read_document(data, "id")
    doc["text"] = doc["text"].replace("\r\n", "\n")
    assert doc["format"] == fmt
    assert local.document_bytes(doc) == data


def test_invalid_hex_and_size():
    with pytest.raises(Fault):
        local.document_bytes({"format": "hex", "text": "01 2"})
    with pytest.raises(Fault):
        local.read_document(b"A" * (local.MAX_EDIT + 1), "id")
    with pytest.raises(Fault):
        local.document_bytes({"format": "text", "text": "1" * (local.MAX_EDIT + 1)})


@pytest.mark.parametrize(
    "name",
    ["../../escape", "/outside", "x\\y", "C:/escape", "x:y", "x//y", "a/../b", "slots/../bad", "slots/bad."],
)
def test_invalid_archive_members_do_not_escape(name, tmp_path, service):
    z = archive(tmp_path / "bad.zip", [(name, b"bad")])
    if "\\" in name:
        z.write_bytes(z.read_bytes().replace(b"x/y", b"x\\y"))
    with pytest.raises(Fault):
        local.catalog(z, "zip")
    with pytest.raises(Fault):
        service.import_archive(z)
    assert not service.session.active()
    assert not service.lib.batches(service.game)


def test_link_and_windows_alias(tmp_path, service):
    link = zipfile.ZipInfo("slots/a")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    z = archive(tmp_path / "linked.zip", [(link, "other")])
    with pytest.raises(Fault):
        local.catalog(z, "zip")
    with pytest.raises(Fault):
        service.import_archive(z)
    z = archive(tmp_path / "duplicate.zip", [("slots/Z", b"x"), ("slots/z", b"y")])
    with pytest.raises(Fault):
        local.catalog(z, "zip")
    with pytest.raises(Fault):
        service.import_archive(z)


def test_corrupt_data_never_commits(tmp_path, service):
    z = archive(tmp_path / "damaged.zip", [("xbox-transfer.json", b'{"schema":2}')], zipfile.ZIP_STORED)
    src = z.read_bytes()
    z.write_bytes(src.replace(b"schema", b"bchema", 1))
    with pytest.raises(Fault) as caught:
        service.import_archive(z)
    assert caught.value.code == "badzip"
    assert not service.lib.batches(service.game)


def test_zip_matches_account_original_and_edit(service, slots, tmp_path):
    s = service
    s.download(s.session.token, slots[:2])
    doc = s.read_file(slots[0], "info.txt")
    doc["text"] = "edited\n"
    s.save_file(slots[0], "info.txt", doc)
    origin = s.active()
    to = tmp_path / "result.zip"
    s.export(to)
    with zipfile.ZipFile(to) as arc:
        manifest = json.loads(arc.read("xbox-transfer.json"))
        assert not (set(manifest["game"]) & {"picture", "poster", "product", "backdrop"})
        assert all(n == "xbox-transfer.json" or n.startswith("slots/") for n in arc.namelist())
        assert arc.testzip() is None
    s.import_archive(to)
    assert origin != s.active() and s.session.current == origin.name
    assert s.read_file(slots[0], "info.txt")["text"] == "edited\n"
    s.replace_file(slots[0], "info.txt", None)
    assert s.read_file(slots[0], "info.txt")["text"] != "edited\n"
    s.view("")
    assert s.read_file(slots[0], "info.txt")["text"] == "edited\n"
    s.import_archive(origin)
    assert s.active() != origin


def test_unrelated_games_and_accounts_keep_different_archives(service, slots, tmp_path):
    s = service
    s.download(s.session.token, slots[:2])
    original = s.active()
    other = tmp_path / "modified.zip"
    s.export(other)
    g = s.game
    s.open_game(list(s.games)[2])
    s.scan()
    with pytest.raises(Fault):
        s.import_archive(original)
    with pytest.raises(Fault):
        s.import_archive(other)
    assert not s.session.viewing
    s.open_game(g.key)
    tracked = ws.load(original, g, full=True)
    target = ws.location(original, tracked["slots"][slots[0]], 0)
    target.write_bytes(bytes(len(target.read_bytes())))
    with pytest.raises(Fault) as caught:
        s.backup()
    assert caught.value.code == "checksum"
    with pytest.raises(Fault):
        s.export(other)


def test_confirmed_replacement_rechecks_both_files(tmp_path, service, slots):
    s = service
    a, b = slots[:2]
    s.download(s.session.token, [a, b])
    src = tmp_path / "src.bin"
    src.write_bytes(b"1")
    first = s.sources.choose(src, "file")[0]["key"]
    old = s.edit_path(b, "info.txt").read_bytes()
    p = s.prepare_place(b, "info.txt", first)
    with pytest.raises(Fault):
        s.place(p["token"], False)
    assert s.edit_path(b, "info.txt").read_bytes() == old
    src.write_bytes(b"235")
    with pytest.raises(Fault):
        s.place(p["token"], True)
    assert s.edit_path(b, "info.txt").read_bytes() == old
    fresh = s.sources.choose(src, "file")[0]["key"]
    p = s.prepare_place(b, "info.txt", fresh)
    s.edit_path(b, "info.txt").write_bytes(b"other")
    with pytest.raises(Fault):
        s.place(p["token"], True)
    assert s.edit_path(b, "info.txt").read_bytes() == b"other"
    p = s.prepare_place(b, "info.txt", fresh)
    s.place(p["token"], True)
    assert s.edit_path(b, "info.txt").read_bytes() == b"235"
    with pytest.raises(Fault):
        s.place(p["token"], True)


def test_local_zip_edit_no_cloud_or_overwrite(service, cloud, tmp_path):
    s = service
    z = archive(tmp_path / "input.zip", [("Folder/saveA", b"one"), ("saveB", b"two")])
    data = s.sources.choose(z, "zip")
    key = data[1]["key"]
    doc = s.sources.item(key).document()
    doc["text"] = "changed"
    with pytest.raises(Fault):
        s.save_local(key, doc, z)
    s.save_local(key, doc, tmp_path / "new")
    assert (tmp_path / "new").read_bytes() == b"changed"
    with zipfile.ZipFile(z) as arc:
        assert arc.read("saveB") == b"two"
    assert not s.session.active() and not cloud.log


def test_export_cannot_overwrite_another_batch(service, slots):
    service.download(service.session.token, slots[:1])
    dest = service.backup() / "xbox-transfer.json"
    old = dest.read_bytes()
    with pytest.raises(Fault):
        service.export(dest)
    assert dest.read_bytes() == old
