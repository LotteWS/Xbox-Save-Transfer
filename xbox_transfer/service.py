from __future__ import annotations

import json
import shutil
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from . import experiments, local, transfer
from . import workspace as ws
from .cloud import XboxCloud
from .gateway import Pipe, history
from .languages import Languages
from .library import Library
from .model import Fault, Game, atomic, file_sha, now, read, require, stamp


@dataclass
class Round:
    start: str = field(default_factory=stamp)
    token: str = ""
    fetched: str = ""
    slots: list = field(default_factory=list)
    versions: dict = field(default_factory=dict)
    current: str = ""
    viewing: str = ""
    last_export: str = ""

    def active(self):
        return self.viewing or self.current


class Service:
    modes = ("xbox",)

    def __init__(self, data: Path, mode="xbox", *, backend=None, report=None):
        self.data = Path(data).resolve()
        self.lib = Library(self.data)
        self.languages = Languages(self.data / "languages")
        lang = self.lib.get("pref:language", "zh-CN")
        self.languages.choose(lang if lang in self.languages.entries else "zh-CN")
        self.default_dir = self.data / "backups"
        self.original_root = self.default_dir
        previous = self.data / "settings.json"
        if previous.is_file():
            try:
                value = read(previous).get("backupRoot")
                if isinstance(value, str) and Path(value).is_absolute():
                    self.original_root = Path(value)
            except (Fault, AttributeError, ValueError):
                pass
        self.report = report or (lambda text: None)
        self.plan = None
        self.experiment = None
        self.backend = backend or XboxCloud
        self.set_mode(mode)
        for name, problem in self.languages.problems:
            self.lib.notify(self.env, self.user, "", "language", "warning", "语言文件未载入", name, problem)

    def set_mode(self, mode):
        require(mode in self.modes, "mode", "未知的运行模式。")
        self.cancel_preview()
        self.sources = local.Sources()
        self.env = mode
        self.user, self.alias = self.lib.get("profile:" + mode, ["", ""])
        self.verified = False
        self.picture = ""
        self.count_request = ""
        self.selected = ""
        self._brief = {}
        self.last_seen = 0
        self.contexts = {}
        self.plan = None
        self._reload()

    def _reload(self):
        rows = self.lib.catalog(self.env, self.user)
        self.games = {g.key: g for g, _ in rows}
        self.meta = {g.key: m for g, m in rows}

    def _account(self, user, alias, picture=""):
        self.experiment = None
        self.cancel_preview()
        if self.user != user:
            self.sources = local.Sources()
            self.contexts.clear()
            self.selected = ""
            self.last_seen = 0
        self._brief.clear()
        self.user, self.alias, self.verified = user, alias, True
        self.picture = picture
        self.count_request = ""
        self._reload()

    @property
    def acquired_key(self):
        return f"acquired:{self.env}:{self.user}"

    def receive(self, user, alias, games, picture=""):
        batch = list({g.key: g for g in games}.values())
        scan = self.lib.record(self.env, user, alias, batch)
        self._account(user, alias, picture)
        self.last_seen = len(batch)
        self.count_request = scan

    def identify(self):
        self.verified = False
        self.count_request = ""
        self.cancel_preview()
        self.report("检查 Windows Xbox 账号")
        with Pipe.connect() as p:
            self.lib.put("profile:" + self.env, [p.user, p.name])
            self._account(p.user, p.name, getattr(p, "picture", ""))

    def connect(self):
        self.verified = False
        self.count_request = ""
        self.cancel_preview()
        self.report("检查 Windows Xbox 账号")
        with Pipe.connect() as p:
            if self.user != p.user:
                self.lib.put("profile:" + self.env, [p.user, p.name])
                self._account(p.user, p.name, getattr(p, "picture", ""))
            self.report("正在读取游戏和封面")
            games = history(p)
            self.receive(p.user, p.name, games, getattr(p, "picture", ""))

    def add_metadata(self, path):
        require(self.verified, "profile", "请先读取当前 Xbox 账号。")
        raw = read(path)
        require(isinstance(raw, dict), "metadata", "请选择游戏元数据 JSON。")
        source = raw.get("target", raw)
        require(
            isinstance(source, dict) and str(source.get("xuid") or self.user) == self.user,
            "account",
            "该元数据属于其他账号。",
        )
        d = source.get("raw_titlehub_entry") or {}
        require(isinstance(d, dict), "metadata", "游戏信息格式不正确。")
        game = Game.titlehub({**d, **source}, self.user, self.env)
        game.target()
        self.lib.record(self.env, self.user, self.alias, [game], "metadata")
        self._reload()
        self.open_game(game.key)

    def open_game(self, key):
        require(key in self.games, "game", "请选择当前账号的游戏。")
        self.sources = local.Sources()
        self.experiment = None
        self.selected = key
        self.contexts.setdefault(key, Round())
        self.lib.tag(self.game, "last_open", now())
        self.meta[key]["opened"] = now()
        self.cancel_preview()

    @property
    def game(self):
        require(self.selected in self.games, "game", "请先选择游戏。")
        return self.games[self.selected]

    @property
    def session(self):
        return self.contexts[self.game.key]

    @property
    def root(self):
        fallback = self.original_root if self.env == "xbox" else self.default_dir
        return Path(self.lib.get("storage:" + self.env, str(fallback)))

    @property
    def base(self):
        return self.lib.location(self.root, self.game)

    def set_root(self, folder):
        p = Path(folder).expanduser().resolve()
        p.mkdir(parents=True, exist_ok=True)
        test = p / (".write-" + uuid.uuid4().hex)
        try:
            with test.open("xb") as f:
                f.write(b"test")
        finally:
            test.unlink(missing_ok=True)
        self.lib.put("storage:" + self.env, str(p))

    def set_pref(self, key, value):
        if key == "language":
            self.languages.choose(value)
            self.lib.put("pref:language", value)
            return
        require(
            key
            in (
                "motion",
                "confirmExit",
                "notifications",
                "showHidden",
                "hideNoSaves",
                "collapsed",
                "compact",
                "view",
                "order",
                "autoConnect",
                "labels",
            ),
            "pref",
            "未知设置。",
        )
        require(
            (
                key == "order"
                and value
                in ("time", "name", "size", "release", "added", "backupDate", "downloadDate", "uploadDate")
            )
            or (key == "view" and value in ("grid", "list"))
            or (key == "motion" and value in ("auto", "off", "on"))
            or (key not in ("order", "view", "motion") and type(value) is bool),
            "pref",
            "设置值无效。",
        )
        self.lib.put("pref:" + key, value)

    def favorite(self, key, flag, value):
        require(key in self.games and flag in ("favorite", "hidden"), "flag", "未找到对应游戏。")
        self.lib.tag(self.games[key], flag, int(bool(value)))
        self.meta[key][flag] = bool(value)

    def active(self):
        return self.lib.find(self.game, self.session.active())

    def _cloud(self):
        require(self.verified, "profile", "当前显示上次枚举的游戏，请重新验证 Xbox 账号。")
        self.game.target()
        c = self.backend(self.game)
        require(c.game.scope == self.game.scope, "scope", "云存档与当前选择不匹配。")
        return c

    def count_game(self, key, request):
        if not request or self.count_request != request or not self.verified:
            return None
        game = self.games.get(key)
        if (
            not game
            or not game.ready
            or not self.lib.execute("SELECT 1 FROM sightings WHERE scan=? AND game=?", (request, key))
        ):
            return None
        checked = now()
        error, total = "", None
        try:
            cloud = self.backend(game)
            try:
                require(cloud.game.scope == game.scope, "scope", "云存档与当前选择不匹配。")
                entries = cloud.entries(display=True) if isinstance(cloud, XboxCloud) else cloud.entries()
                if getattr(cloud, "storage_absent", False):
                    error = "no_data"
                else:
                    total = len(entries)
            finally:
                cloud.close()
        except Exception as exc:
            error = exc.code if isinstance(exc, Fault) else type(exc).__name__
        if self.count_request != request or not self.verified or self.user != game.user:
            return None
        return self.lib.count_saves(game, total, error, checked)

    def scan(self):
        self.report("正在读取云存档列表")
        c = self._cloud()
        try:
            entries = c.entries(display=True) if isinstance(c, XboxCloud) else c.entries()
            if getattr(c, "storage_absent", False):
                self.lib.count_saves(self.game, None, "no_data")
            else:
                self.lib.count_saves(self.game, len(entries))
            round = Round()
            for k, e in entries.items():
                row = ws.info(e, self.game)
                try:
                    round.versions[k] = ws.index_version(e, c)
                except Fault as problem:
                    if problem.code in {"account", "profile", "http_401", "disconnect"}:
                        raise
                    row["error"] = str(problem)
                round.slots.append(row)
            round.token = uuid.uuid4().hex
            round.fetched = now()
            self.contexts[self.selected] = round
            self.cancel_preview()
        finally:
            c.close()

    def download(self, token, names):
        s = self.session
        require(token and token == s.token, "stale", "这份列表已失效，请使用最新列表。")
        c = self._cloud()
        try:
            root = self.lib.find(self.game, s.current) if s.current else None
            p = ws.put_download(c, self.base, self.lib, names, s.versions, root, self.report)
            s.current = p.name
            s.viewing = ""
            s.last_export = ""
            self.cancel_preview()
            self.lib.event(self.game, "下载存档", directory=p)
        finally:
            c.close()

    def previous(self):
        return next(iter(self.lib.batches(self.game, self.session.start, ws.DOWNLOADS)), None)

    def view(self, batch):
        if batch:
            folder = self.lib.find(self.game, batch)
            ws.load(folder, self.game)
        next_view = batch if batch != self.session.current else ""
        if self.session.viewing != next_view:
            self.session.last_export = ""
        self.session.viewing = next_view
        self.cancel_preview()

    def backup(self):
        self.report("保存带时间戳的备份")
        result = ws.duplicate(self.active(), self.base, self.game, self.lib)
        self.session.last_export = result.name
        self.lib.event(self.game, "手动备份", directory=result)
        return result

    def export(self, path):
        self.check_export_path(path)
        ws.export_zip(self.active(), self.game, Path(path))
        self.lib.event(self.game, "导出 ZIP", directory=Path(path).parent)

    def import_archive(self, path):
        from . import legacy

        file = Path(path)
        if file.is_dir() and (file / legacy.INDEX).is_file() and not (file / ws.INDEX).exists():
            folder = legacy.convert(file, self.base, self.game, self.lib)
        elif file.is_dir():
            folder = ws.duplicate(file, self.base, self.game, self.lib, "import")
        else:
            folder = ws.import_zip(file, self.base, self.game, self.lib)
        self.view(folder.name)
        self.lib.event(self.game, "导入备份", directory=folder)

    def pick_batch(self, uid):
        return self.lib.find(self.game, uid)

    def edit_path(self, container, name):
        root = self.active()
        b = ws.load(root, self.game)
        slot = b["slots"].get(container)
        require(slot, "container", "该存档不在当前批次中。")
        for i, f in enumerate(slot["files"]):
            if f["name"] == name:
                return ws.location(root, slot, i, True)
        raise Fault("file", "找不到该文件。")

    def replace_file(self, container, name, path):
        ws.swap_file(self.active(), self.game, container, name, path)
        self.cancel_preview()
        self.lib.event(self.game, "替换文件" if path is not None else "还原文件", directory=self.active())

    def read_file(self, container, name):
        p = self.edit_path(container, name)
        require(p.stat().st_size <= 2 * 1024 * 1024, "large", "大于 2 MiB 的文件请使用外部编辑器。")
        return local.read_document(p.read_bytes(), self.session.active())

    def save_file(self, container, name, doc):
        p = self.edit_path(container, name)
        require(
            doc.get("batch") == self.session.active() and file_sha(p) == doc.get("sha"),
            "stale_edit",
            "当前文件或批次已变化，请重新打开。",
        )
        atomic(p, local.document_bytes(doc))
        self.cancel_preview()
        self.lib.event(self.game, "保存文件", directory=self.active())

    def prepare_place(self, container, name, key):
        self.cancel_preview()
        return self.sources.preview(
            self.selected, self.session.active(), container, name, self.edit_path(container, name), key
        )

    def place(self, token, confirmed):
        plan = self.sources.change
        require(plan, "place", "放入操作已过期。")
        dest = self.edit_path(plan["container"], plan["name"])
        change = self.sources.place(dest, token, self.selected, self.session.active(), confirmed)
        self.lib.event(
            self.game, "放入文件", directory=dest.parent, detail=change["container"] + " · " + change["name"]
        )
        return change

    def check_export_path(self, to):
        dest = Path(to).resolve()
        require(
            dest != self.lib.file.resolve()
            and not any(
                dest.is_relative_to(Path(r["folder"]).resolve())
                for r in self.lib.execute("SELECT folder FROM batches")
            ),
            "destination",
            "请保存到备份批次以外的目录。",
        )
        require(
            not dest.is_relative_to((self.data / "simulation").resolve()), "destination", "请另选保存位置。"
        )

    def save_local(self, key, doc, path):
        src = self.sources.item(key)
        self.check_export_path(path)
        require(Path(path).resolve() != src.path().resolve(), "destination", "请另存为一个新文件以保留来源。")
        require(
            doc.get("batch") == key and src.inspect() == doc.get("sha"),
            "source_changed",
            "来源已更改，请重新打开。",
        )
        atomic(Path(path), local.document_bytes(doc))

    def restore_point(self):
        batch = self.session.active()
        if batch:
            return self.lib.get("undo:" + self.game.key + ":" + batch)

    def preview(self, names, mode="upload", backup=""):
        self.cancel_preview()
        require(self.verified, "profile", "请先连接 Xbox 账号。")
        root = self.active()
        if mode == "undo":
            point = self.restore_point()
            require(point, "restore", "当前批次没有可撤销的发送记录。")
            backup, names = point
        elif mode == "restore":
            require(backup and backup != root.name, "restore", "请选择其他备份。")
        else:
            require(mode == "upload", "mode", "未知的发送模式。")
            backup = ""
        source = self.lib.find(self.game, backup) if backup else None
        plan, folder = transfer.prepare(root, self.game, names, self.base / "transfers", source)
        self.plan = (plan, folder)
        preview = transfer.summary(plan)
        for item in preview["containers"]:
            item.update(ws.display_slot(self.game, item["name"], item["label"]))
        return preview

    def cancel_preview(self):
        if self.plan:
            plan, folder = self.plan
            self.plan = None
            if folder.name == plan["id"] and not (folder / "journal.json").exists():
                shutil.rmtree(folder, ignore_errors=True)

    def send(self, token, confirmed):
        require(
            confirmed is True and self.plan and token == self.plan[0]["id"],
            "confirm",
            "预览已失效或尚未确认。",
        )
        plan, directory = self.plan
        try:
            c = self._cloud()
        except Exception:
            self.cancel_preview()
            raise
        self.plan = None
        operation = "恢复备份" if plan["mode"] == "restore" else "发送存档"
        try:
            result = transfer.execute(c, self.base, self.lib, self.active(), plan, directory, self.report)
            s = self.session
            if result.get("after"):
                uid = result["after"]
                if s.viewing:
                    s.viewing = uid
                else:
                    s.current = uid
                if plan["mode"] == "upload":
                    self.lib.put(
                        "undo:" + self.game.key + ":" + uid, [result["before"], list(plan["changes"])]
                    )
                s.last_export = ""
            notices = []
            if result.get("refreshIssue"):
                notices.append("已验证云端写入，但未能刷新本地批次。请重新下载。")
            if result.get("unlockIssue"):
                notices.append("写入已核实，但解除云锁未得到确认。")
            self.lib.event(
                self.game, operation, "已验证" if not notices else "有提醒", directory, " ".join(notices)
            )
            return {
                "verified": True,
                "warnings": notices,
                "written": list(plan["changes"]),
                "restored": plan["mode"] == "restore",
            }
        except Exception as e:
            self.lib.event(
                self.game,
                operation,
                "待核对" if getattr(e, "code", None) == "uncertain" else "未完成",
                directory,
                str(e) if isinstance(e, Fault) else type(e).__name__,
            )
            raise
        finally:
            c.close()

    def verify_last(self):
        f = self.lib.get("last:" + self.game.key)
        require(f, "last", "这个游戏还没有写入记录。")
        c = self._cloud()
        try:
            outcomes = transfer.reconcile(c, Path(f))
            self.lib.event(
                self.game,
                "只读核对",
                "完成",
                Path(f).parent,
                " · ".join(k + " " + v for k, v in outcomes.items()),
            )
            return outcomes
        finally:
            c.close()

    def public(self, *, reuse=False):
        games = []
        backup_items, records = self.lib.local_index(self.env, self.user, ws.DOWNLOADS)
        acquired = self.lib.get(self.acquired_key, "")
        acquired_keys = [
            r[0]
            for r in self.lib.execute(
                """SELECT s.game FROM sightings s JOIN scans a ON a.id=s.scan
               WHERE a.id=? AND a.env=? AND a.account=? ORDER BY s.ordinal""",
                (acquired, self.env, self.user),
            )
        ]
        for k, g in self.games.items():
            meta = self.meta[k]
            games.append(
                {
                    **meta,
                    "key": k,
                    "name": g.name,
                    "id": g.title,
                    "devices": g.devices,
                    "ready": g.ready,
                    "last": g.last,
                    "publisher": g.publisher,
                    "genre": g.genre,
                    "released": g.released,
                    "description": g.synopsis,
                    "backups": 0,
                    "latest": "",
                    "cloudCount": None,
                    **records.get(k, {}),
                    "missing": (("SCID " if not g.scid else "") + ("PFN" if not g.pfn else "")).strip()
                    or ("SCID / PFN" if not g.ready else ""),
                }
            )
        preferences = {
            r[0][5:]: json.loads(r[1])
            for r in self.lib.execute("SELECT key,value FROM preferences WHERE key LIKE 'pref:%'")
        }
        state = dict(
            env=self.env,
            alias=self.alias,
            user=self.user,
            verified=self.verified,
            acquired=acquired,
            acquiredKeys=acquired_keys,
            backupItems=backup_items,
            games=games,
            root=str(self.root),
            activeKey=self.selected,
            prefs=preferences,
            experiments=experiments.flags(self),
            events=self.lib.events(self.env, self.user),
            notifications=self.lib.inbox(self.env, self.user),
            languages=self.languages.public(),
        )
        if self.selected:
            s = self.session
            b = self.lib.batches(self.game)
            current = view = None
            warning = ""
            try:
                wanted = {(self.game.key, uid) for uid in (s.current, s.viewing) if uid}
                self._brief = {k: v for k, v in self._brief.items() if reuse and k in wanted}

                def describe(uid):
                    identity = (self.game.key, uid)
                    if identity not in self._brief:
                        self._brief[identity] = ws.describe(self.lib.find(self.game, uid), self.game)
                    return deepcopy(self._brief[identity])

                if s.current:
                    current = describe(s.current)
                view = describe(s.viewing) if s.viewing else current
            except (Fault, OSError) as e:
                warning = " · ".join(x for x in (str(e), getattr(e, "detail", "")) if x)
            state["round"] = dict(
                token=s.token,
                slots=s.slots,
                fetched=s.fetched,
                current=current,
                active=view,
                previous=self.previous(),
                batches=b,
                viewing=s.viewing,
                warning=warning,
                restore=bool(self.restore_point()),
                canCheck=bool(self.lib.get("last:" + self.game.key)),
                lastExport=s.last_export,
                scid=self.game.scid,
                pfn=self.game.pfn,
            )
        return state

    def close(self):
        self.cancel_preview()
        self.lib.close()
