from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from .model import Game, encode, now, require, stamp


class Library:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.file = directory / "library.sqlite3"
        self.lock = threading.RLock()
        self.con = sqlite3.connect(self.file, timeout=12, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript("""
          PRAGMA foreign_keys=ON;
          PRAGMA journal_mode=WAL;
          CREATE TABLE IF NOT EXISTS preferences(
            key TEXT PRIMARY KEY, value TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS scans(
            id TEXT PRIMARY KEY, env TEXT, account TEXT, alias TEXT, when_utc TEXT, origin TEXT);
          CREATE TABLE IF NOT EXISTS games(
            key TEXT PRIMARY KEY, env TEXT, account TEXT, info TEXT, seen TEXT, last_open TEXT,
            favorite INTEGER DEFAULT 0, hidden INTEGER DEFAULT 0);
          CREATE TABLE IF NOT EXISTS sightings(
            scan TEXT REFERENCES scans(id), game TEXT REFERENCES games(key), info TEXT, ordinal INTEGER,
            PRIMARY KEY(scan, game));
          CREATE INDEX IF NOT EXISTS game_sightings ON sightings(game,scan);
          CREATE TABLE IF NOT EXISTS batches(
            uid TEXT PRIMARY KEY, game TEXT REFERENCES games(key), folder TEXT UNIQUE,
            kind TEXT, original_info TEXT, started TEXT, updated TEXT, count INTEGER, parent TEXT);
          CREATE TABLE IF NOT EXISTS events(
            seq INTEGER PRIMARY KEY, game TEXT, label TEXT, status TEXT, when_utc TEXT, folder TEXT, detail TEXT);
          CREATE INDEX IF NOT EXISTS game_events ON events(game,seq);
          CREATE TABLE IF NOT EXISTS cloud_counts(
            game TEXT PRIMARY KEY REFERENCES games(key), total INTEGER, checked TEXT, error TEXT);
          CREATE TABLE IF NOT EXISTS paths(
            root TEXT, game TEXT, folder TEXT, PRIMARY KEY(root,game));
          CREATE INDEX IF NOT EXISTS game_batches ON batches(game,started);
          CREATE INDEX IF NOT EXISTS account_games ON games(env,account);
          CREATE TABLE IF NOT EXISTS messages(
            seq INTEGER PRIMARY KEY, env TEXT, account TEXT, game TEXT, when_utc TEXT, operation TEXT,
            status TEXT, title TEXT, body TEXT, diagnostics TEXT, unread INTEGER DEFAULT 1);
          CREATE INDEX IF NOT EXISTS user_messages ON messages(env,account,seq);
        """)

    def execute(self, sql, args=()):
        with self.lock, self.con:
            return self.con.execute(sql, args).fetchall()

    def get(self, k, default=None):
        rows = self.execute("SELECT value FROM preferences WHERE key=?", (k,))
        return json.loads(rows[0][0]) if rows else default

    def put(self, k, v):
        self.execute("INSERT OR REPLACE INTO preferences VALUES(?,?)", (k, encode(v).decode()))

    def record(self, env, user, alias, games, origin="history"):
        scan, when = stamp(), now()
        require(
            all(g.env == env and g.user == user for g in games),
            "mixed",
            "不能把不同账号的游戏记入同一次枚举。",
        )
        with self.lock, self.con:
            c = self.con
            c.execute("INSERT INTO scans VALUES(?,?,?,?,?,?)", (scan, env, user, alias, when, origin))
            for n, g in enumerate(games):
                text = encode(g.json()).decode()
                identity = encode(g.identity()).decode()
                past = c.execute(
                    """SELECT s.scan,s.info FROM sightings s JOIN scans a ON a.id=s.scan
                       WHERE s.game=? AND a.origin=? ORDER BY s.scan DESC""",
                    (g.key, origin),
                ).fetchall()
                kept = False
                for entry in past:
                    prior = json.loads(entry["info"])
                    if not kept and prior.get("name") != g.name:
                        compact = {k: prior.get(k, "") for k in g.identity()}
                        c.execute(
                            "UPDATE sightings SET info=? WHERE scan=? AND game=?",
                            (encode(compact).decode(), entry["scan"], g.key),
                        )
                        kept = True
                    else:
                        c.execute("DELETE FROM sightings WHERE scan=? AND game=?", (entry["scan"], g.key))
                c.execute(
                    """INSERT INTO games(key,env,account,info,seen) VALUES(?,?,?,?,?)
                    ON CONFLICT(key) DO UPDATE SET info=excluded.info,seen=excluded.seen""",
                    (g.key, env, user, text, scan),
                )
                c.execute("INSERT INTO sightings VALUES(?,?,?,?)", (scan, g.key, identity, n))
            if origin == "history":
                c.execute(
                    "INSERT OR REPLACE INTO preferences VALUES(?,?)",
                    (f"acquired:{env}:{user}", json.dumps(scan)),
                )
            c.execute(
                """DELETE FROM scans WHERE env=? AND account=? AND origin=? AND id<>?
                   AND NOT EXISTS (SELECT 1 FROM sightings WHERE scan=scans.id)""",
                (env, user, origin, scan),
            )
            c.execute(
                "INSERT OR REPLACE INTO preferences VALUES(?,?)",
                ("profile:" + env, json.dumps([user, alias])),
            )
        return scan

    def catalog(self, env, user):
        rows = self.execute(
            """SELECT g.*, s.ordinal, (SELECT origin FROM scans WHERE id=g.seen) AS origin,
                (SELECT COUNT(*) FROM batches b WHERE b.game=g.key) AS backups
                FROM games g LEFT JOIN sightings s ON g.key=s.game AND g.seen=s.scan
                WHERE env=? AND account=? ORDER BY g.seen DESC, s.ordinal""",
            (env, user),
        )
        return [
            (
                Game.parse(json.loads(r["info"])),
                dict(
                    favorite=bool(r["favorite"]),
                    hidden=bool(r["hidden"]),
                    opened=r["last_open"] or "",
                    backups=r["backups"],
                    seen=r["seen"],
                    source=r["origin"],
                ),
            )
            for r in rows
        ]

    def tag(self, g, flag, value):
        require(flag in {"favorite", "hidden", "last_open"}, "flag", "无效的游戏属性。")
        self.execute(f"UPDATE games SET {flag}=? WHERE key=?", (value, g.key))

    def location(self, root, g):
        root = Path(root).resolve()
        key = str(root).casefold()
        from .model import inside, slug

        saved = self.execute("SELECT folder FROM paths WHERE root=? AND game=?", (key, g.key))
        folder = saved[0][0] if saved else f"{g.env}-{g.account}/{slug(g.name, 28)}-{g.title}-{g.key[:12]}"
        self.execute("INSERT OR IGNORE INTO paths VALUES(?,?,?)", (key, g.key, folder))
        return inside(root, folder)

    def register(self, folder, batch):
        g = Game.parse(batch["game"])
        path = str(Path(folder).resolve())
        with self.lock, self.con:
            row = self.con.execute("SELECT game,folder FROM batches WHERE uid=?", (batch["uid"],)).fetchone()
            require(
                not row or (row[0] == g.key and row[1] == path), "batch_conflict", "备份记录与已有批次冲突。"
            )
            self.con.execute(
                """INSERT INTO batches VALUES(?,?,?,?,?,?,?,?,?)
                ON CONFLICT(uid) DO UPDATE SET count=excluded.count,updated=excluded.updated""",
                (
                    batch["uid"],
                    g.key,
                    path,
                    batch["kind"],
                    encode(g.json()).decode(),
                    batch["started"],
                    batch["updated"],
                    len(batch["slots"]),
                    batch.get("parent", ""),
                ),
            )

    def batches(self, g, prior_to=None, kinds=()):
        sql = "SELECT uid,folder,kind,started,updated,count,parent FROM batches WHERE game=?"
        args = [g.key]
        if prior_to:
            sql += " AND uid<?"
            args.append(prior_to)
        if kinds:
            sql += " AND kind IN (" + ",".join("?" for _ in kinds) + ")"
            args += list(kinds)
        return [dict(r) for r in self.execute(sql + " ORDER BY uid DESC", args)]

    def find(self, g, uid):
        rows = self.execute("SELECT folder FROM batches WHERE game=? AND uid=?", (g.key, uid))
        require(rows, "batch", "找不到属于当前账号和游戏的该次备份。")
        return Path(rows[0][0])

    def event(self, g, label, status="完成", directory="", detail=""):
        self.execute(
            "INSERT INTO events(game,label,status,when_utc,folder,detail) VALUES (?,?,?,?,?,?)",
            (g.key if g else "", label, status, now(), str(directory), detail),
        )

    def count_saves(self, game, total, error="", checked=None):
        with self.lock, self.con:
            self.con.execute(
                """INSERT INTO cloud_counts VALUES(?,?,?,?)
                ON CONFLICT(game) DO UPDATE SET total=excluded.total,
                    checked=excluded.checked,error=excluded.error
                WHERE excluded.checked >= cloud_counts.checked""",
                (game.key, total, checked or now(), error),
            )
            row = self.con.execute("SELECT * FROM cloud_counts WHERE game=?", (game.key,)).fetchone()
            return self._cloud_status(row)

    @staticmethod
    def _cloud_status(row):
        missing = row["error"] == "no_data"
        return dict(
            cloudCount=row["total"],
            cloudMissing=missing,
            cloudError="" if missing else row["error"],
            cloudChecked=row["checked"],
        )

    def local_index(self, env, user, downloads):
        scope = (env, user)
        items = [
            dict(r)
            for r in self.execute(
                """SELECT b.uid,b.game AS key,b.kind,b.started,b.updated,b.count
               FROM batches b JOIN games g ON b.game=g.key
               WHERE g.env=? AND g.account=? ORDER BY b.updated DESC,b.uid DESC""",
                scope,
            )
        ]
        summaries = {}
        for item in items:
            row = summaries.setdefault(item["key"], {})
            row["backups"] = row.get("backups", 0) + 1
            row.setdefault("latest", item["updated"])
            if item["kind"] in downloads:
                row.setdefault("operationUid", item["uid"])
                row.setdefault("operationAt", item["updated"])
            if item["kind"] == "download":
                row.setdefault("downloadDate", item["updated"])
            if item["kind"] in ("backup", "before", "draft", "import"):
                row.setdefault("backupDate", item["updated"])
        labels = {
            "已删除选中的云存档": "delete",
            "已清空此游戏的云存档": "clear",
            "已删除选中的容器": "drop",
            "已创建容器": "create",
            "文件已上传到指定容器": "upload",
            "文件已上传到容器外": "upload",
            "已撤销上次删除": "undo",
            "下载存档": "download",
            "手动备份": "backup",
            "导出 ZIP": "export",
            "导入备份": "import",
            "放入文件": "place",
            "发送存档": "upload",
            "恢复备份": "restore",
            "只读核对": "check",
            "保存文件": "save",
            "替换文件": "replace",
            "还原文件": "reset",
        }
        for r in self.execute(
            """WITH recent AS (
                 SELECT e.game,e.label,MAX(e.seq) AS seq
                 FROM events e JOIN games g ON g.key=e.game
                 WHERE g.env=? AND g.account=? AND e.status IN ('完成','已验证','有提醒')
                 GROUP BY e.game,e.label)
               SELECT e.game,e.seq,e.label,e.when_utc FROM recent
               JOIN events e ON e.seq=recent.seq ORDER BY e.seq DESC""",
            scope,
        ):
            action = labels.get(r["label"])
            if not action:
                continue
            row = summaries.setdefault(r["game"], {})
            if "historySeq" not in row:
                row.update(historySeq=r["seq"], historyAt=r["when_utc"], historyAction=action)
            if action == "upload":
                row["uploadDate"] = r["when_utc"]
            elif action == "download":
                row["downloadDate"] = r["when_utc"]
        for r in self.execute(
            """SELECT c.* FROM cloud_counts c JOIN games g ON g.key=c.game
               WHERE g.env=? AND g.account=?""",
            scope,
        ):
            summaries.setdefault(r["game"], {}).update(self._cloud_status(r))
        return items, summaries

    def events(self, env, user):
        rows = self.execute(
            """SELECT seq,game,label,status,when_utc,folder,detail FROM events
              JOIN games ON games.key=events.game WHERE env=? AND account=? ORDER BY seq DESC LIMIT 180""",
            (env, user),
        )
        return [dict(r) for r in rows]

    def notify(self, env, user, game, operation, status, title, body, diagnostics):
        with self.lock, self.con:
            c = self.con.execute(
                """INSERT INTO messages(env,account,game,when_utc,operation,status,title,body,diagnostics)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (env, user, game, now(), operation, status, title, body, diagnostics),
            )
            if operation in {"connect", "profile", "artMiss", "countReport"}:
                self.con.execute(
                    """DELETE FROM messages WHERE env=? AND account=? AND operation=? AND status=?
                       AND seq NOT IN (SELECT seq FROM messages
                         WHERE env=? AND account=? AND operation=? AND status=?
                         ORDER BY seq DESC LIMIT ?)""",
                    (
                        env,
                        user,
                        operation,
                        status,
                        env,
                        user,
                        operation,
                        status,
                        1 if status == "success" else 20,
                    ),
                )
            return c.lastrowid

    def inbox(self, env, user):
        return [
            dict(r)
            for r in self.execute(
                """SELECT seq,game,when_utc,operation,status,title,body,diagnostics,unread
                    FROM messages WHERE env=? AND account IN (?, '') AND operation<>'mode'
                    ORDER BY seq DESC LIMIT 300""",
                (env, user),
            )
        ]

    def acknowledge(self, env, user, seq=None):
        self.execute(
            """UPDATE messages SET unread=0 WHERE env=? AND account IN (?, '') AND (seq=? OR ? IS NULL)""",
            (env, user, seq, seq),
        )

    def acknowledge_many(self, env, user, keys):
        with self.lock, self.con:
            self.con.executemany(
                "UPDATE messages SET unread=0 WHERE env=? AND account IN (?, '') AND seq=?",
                [(env, user, int(seq)) for seq in keys],
            )

    def close(self):
        with self.lock:
            self.con.close()
