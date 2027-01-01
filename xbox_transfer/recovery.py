from __future__ import annotations

import json
import sqlite3
import tempfile
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from . import workspace as ws
from .model import Manifest, encode, now, require, sha


@contextmanager
def recovery_store(directory):
    with closing(sqlite3.connect(Path(directory) / "deletions.sqlite3", timeout=20)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA secure_delete=ON")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS deletions(
                id INTEGER PRIMARY KEY AUTOINCREMENT, game TEXT NOT NULL, created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS containers(
                batch INTEGER REFERENCES deletions(id) ON DELETE CASCADE, name TEXT NOT NULL,
                entry BLOB NOT NULL, manifest BLOB NOT NULL, sent INTEGER DEFAULT 0,
                PRIMARY KEY(batch,name));
            CREATE TABLE IF NOT EXISTS files(
                batch INTEGER, slot TEXT, name TEXT, checksum TEXT NOT NULL, data BLOB NOT NULL,
                PRIMARY KEY(batch,slot,name),
                FOREIGN KEY(batch,slot) REFERENCES containers(batch,name) ON DELETE CASCADE);
        """)
        yield db


def latest(db, game):
    row = db.execute(
        """SELECT id,created FROM deletions WHERE game=? AND EXISTS
           (SELECT 1 FROM containers WHERE batch=deletions.id AND sent=1)
           ORDER BY id DESC LIMIT 1""", (game.key,)
    ).fetchone()
    if not row:
        return None
    names = [
        item[0] for item in db.execute(
            "SELECT name FROM containers WHERE batch=? AND sent=1 ORDER BY rowid", (row[0],)
        )
    ]
    return dict(id=row[0], time=row[1], count=len(names), names=names)


def file_data(db, batch, key, name):
    row = db.execute(
        "SELECT checksum,data FROM files WHERE batch=? AND slot=? AND name=?", (batch, key, name)
    ).fetchone()
    require(row and sha(row[1]) == row[0], "checksum", "删除副本校验失败。", key + " · " + name)
    return row[1], row[0]


def snapshot(db, cloud, rows, keys, progress):
    progress("正在保存删除副本")
    with db:
        batch = db.execute(
            "INSERT INTO deletions(game,created) VALUES(?,?)", (cloud.game.key, now())
        ).lastrowid
        for key in keys:
            entry = rows[key]
            m = ws.current(cloud, key, entry)
            require(m.etag == entry["etag"], "conflict", "请刷新后重新选择存档。", key)
            db.execute(
                "INSERT INTO containers(batch,name,entry,manifest) VALUES(?,?,?,?)",
                (batch, key, encode(entry), encode(m.raw)),
            )
            for part in m.parts:
                data = cloud.content(part)
                db.execute(
                    "INSERT INTO files VALUES(?,?,?,?,?)", (batch, key, part.name, sha(data), data)
                )
                del data
            require(ws.current(cloud, key, entry).version == m.version, "conflict", "请刷新后重新选择存档。", key)
        db.execute("DELETE FROM deletions WHERE id NOT IN (SELECT id FROM deletions ORDER BY id DESC LIMIT 10)")
    for key in keys:
        entry, m = saved_container(db, batch, key)
        require(entry == rows[key], "checksum", "删除副本校验失败。", key)
        for part in m.parts:
            file_data(db, batch, key, part.name)
    return batch


def saved_container(db, batch, key):
    record = db.execute(
        "SELECT entry,manifest FROM containers WHERE batch=? AND name=?", (batch, key)
    ).fetchone()
    require(record, "missing", "找不到删除副本。", key)
    entry, raw = (json.loads(data) for data in record)
    require(entry["fileName"] == key, "checksum", "删除副本校验失败。", key)
    return entry, Manifest(entry["etag"], raw)


def mark_attempt(db, batch, key):
    with db:
        cursor = db.execute("UPDATE containers SET sent=1 WHERE batch=? AND name=?", (batch, key))
        require(cursor.rowcount == 1, "missing", "找不到删除副本。", key)


def discard(db, batch, game):
    with db:
        db.execute("DELETE FROM deletions WHERE id=? AND game=?", (batch, game.key))


def verify_contents(db, batch, cloud, key, entry):
    original, expected = saved_container(db, batch, key)
    actual = ws.current(cloud, key, entry)
    require(set(actual.refs) == set(expected.refs), "conflict", "同名容器已有其他内容，已保留云端存档。", key)
    for part in actual.parts:
        data, _ = file_data(db, batch, key, part.name)
        require(cloud.content(part) == data, "conflict", "同名容器已有其他内容，已保留云端存档。", key)
    require(actual.version == ws.current(cloud, key, entry).version, "conflict", "请刷新后重新选择存档。", key)


def restore_files(db, batch, key, cloud):
    entry, m = saved_container(db, batch, key)
    refs = {}
    for part in m.parts:
        data, digest = file_data(db, batch, key, part.name)
        if cloud.read_object(part.ref) == data:
            refs[part.name] = part.ref
            continue
        ident = str(uuid.uuid4())
        with tempfile.TemporaryDirectory(prefix="xst-recovery-") as folder:
            path = Path(folder) / ident
            path.write_bytes(data)
            cloud.upload(ident, path, lambda done, total: None, expected=digest)
        refs[part.name] = ident
    return entry, refs
