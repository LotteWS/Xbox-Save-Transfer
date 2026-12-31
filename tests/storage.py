from __future__ import annotations

import uuid
from pathlib import Path

from xbox_transfer.cloud import XboxCloud
from xbox_transfer.desktop import Desktop as BaseDesktop
from xbox_transfer.model import Fault, Game, Manifest, atomic, encode, now, read, require, save, sha
from xbox_transfer.service import Service as BaseService

DEMO_NAMES = (
    "Cloud Trails",
    "星港漫游",
    "山野来信",
    "星河竞速",
    "深海观测站",
    "风之遗迹",
    "极地列车",
    "暮光远航",
    "雨夜球场",
    "黎明计划",
    "长夏物语",
    "回声谷",
    "光影档案",
    "铁道探险",
    "蔚蓝之岛",
    "无尽征途",
)


def demo_games(user="1000"):
    return [
        Game(
            "demo",
            user,
            str(750000 + i),
            str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:xbox_transfer:" + str(i))),
            "XboxSaveTransfer.Demo" + str(i) + "_simulator",
            name,
            devices=("XboxSeries", "PC") if i % 3 else ("XboxSeries",),
            last=f"2026-12-{28 - i:02d}T10:00:00Z",
            publisher="Offline",
            genre=("探索", "冒险", "竞速", "模拟")[i % 4],
        )
        for i, name in enumerate(DEMO_NAMES)
    ]


class SimCloud:
    def __init__(self, game, directory):
        require(game.env == "demo", "sim", "模拟环境只接受虚拟游戏。")
        self.game = game
        self.home = Path(directory) / game.key
        self.index = self.home / "cloud.json"
        self.lockfile = self.home / "write.lock"
        self.lock = None
        self.log = []
        self.hook = None
        if not self.index.exists():
            records = {}
            for i in range(1, 11):
                body = encode(
                    {
                        "game": game.name,
                        "player": game.user,
                        "slot": i,
                        "progress": i * 9,
                        "coins": 1200 + i * 10,
                    }
                )
                items = []
                for name, data in [
                    ("state.json", body),
                    ("info.txt", f"{game.name} · {i}\n".encode()),
                    ("world.bin", bytes(range(128)) * i * 64),
                ]:
                    oid = str(uuid.uuid4())
                    atomic(self.home / oid, data)
                    items.append({"name": name, "atom": oid, "size": len(data)})
                records[f"Slot{i:02},savedGame"] = {
                    "id": i,
                    "version": 1,
                    "at": f"2026-12-{i + 2:02d}T08:00:00Z",
                    "parts": items,
                }
            save(self.index, records)

    def event(self, kind, subject=""):
        self.log.append((kind, subject))
        if self.hook:
            self.hook(kind, subject)

    def entries(self):
        self.event("list")
        return {
            k: dict(
                fileName=k, displayName=f"存档 {v['id']:02}", clientFileTime=v["at"], etag=str(v["version"])
            )
            for k, v in read(self.index).items()
        }

    def manifest(self, name, hint=""):
        self.event("manifest", name)
        data = read(self.index)
        require(name in data, "removed", "模拟存档已移除。")
        s = data[name]
        return Manifest(str(s["version"]), {"atoms": s["parts"], "unknownMetadata": {"keep": True}})

    def content(self, part):
        self.event("get", part.ref)
        return (self.home / part.ref).read_bytes()

    def acquire(self):
        self.event("lock")
        try:
            self.lock = self.lockfile.open("x")
        except FileExistsError:
            raise Fault("locked", "模拟存档正由另一个任务使用。") from None

    def release(self, attempted):
        if self.lock:
            self.lock.close()
            self.lockfile.unlink()
            self.lock = None
        self.event("unlock", attempted)

    def upload(self, ident, path, progress, *, expected=None):
        require(self.lock and not (self.home / ident).exists(), "sim_upload", "模拟写入状态不正确。")
        self.event("upload", ident)
        data = path.read_bytes()
        require(expected is None or sha(data) == expected, "tamper", "发送内容与预览不同，已停止。")
        atomic(self.home / ident, data)
        progress(len(data), len(data))

    def publish(self, entry, refs, etag):
        k = entry["fileName"]
        self.event("put", k)
        data = read(self.index)
        v = data[k]
        require(self.lock and etag == str(v["version"]), "conflict", "模拟云存档发生变化。")
        v["parts"] = [
            dict(name=key, atom=oid, size=(self.home / oid).stat().st_size) for key, oid in refs.items()
        ]
        v["version"] += 1
        v["at"] = now()
        save(self.index, data)
        self.event("published", k)

    def close(self):
        if self.lock:
            self.release(False)


class Service(BaseService):
    modes = ("xbox", "demo")

    def __init__(self, data, mode="demo", **kwargs):
        super().__init__(data, mode, backend=self.storage, **kwargs)

    def storage(self, game):
        if game.env == "demo":
            return SimCloud(game, self.data / "simulation")
        return XboxCloud(game)

    def set_mode(self, mode):
        super().set_mode(mode)
        if mode == "demo":
            self.demo()

    def demo(self, user="1000"):
        assert self.env == "demo"
        self.receive(user, "OfflinePlayer" if user == "1000" else "SecondPlayer", demo_games(user))

    def identify(self):
        if self.env == "xbox":
            return super().identify()

    def connect(self):
        if self.env == "demo":
            return self.demo(self.user or "1000")
        return super().connect()


class Desktop(BaseDesktop):
    _service = Service
