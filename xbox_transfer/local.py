from __future__ import annotations

import hashlib
import os
import stat
import tempfile
import uuid
import zipfile
import zlib
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from .model import Fault, file_sha, inside, replace_ready, require, sha

MAX_EDIT = 2 * 1024**2
MAX_FILE = 2 * 1024**3
MAX_ENTRIES = 10000
BAD_ARCHIVE = (zipfile.BadZipFile, zlib.error, RuntimeError, OverflowError, EOFError, NotImplementedError)


def read_document(raw, scope):
    require(len(raw) <= MAX_EDIT, "large", "大于 2 MiB 的文件请使用外部编辑器。")
    fmt = "hex"
    try:
        value = raw.decode("utf8")
        if not any(ord(x) < 32 and x not in "\t\r\n" for x in value):
            if "\r" not in value:
                fmt = "text"
            elif "\r" not in value.replace("\r\n", "") and "\n" not in value.replace("\r\n", ""):
                fmt = "crlf"
    except UnicodeError:
        pass
    if fmt == "hex":
        value = "\n".join(raw[p : p + 16].hex(" ") for p in range(0, len(raw), 16))
    return dict(text=value, format=fmt, sha=sha(raw), size=len(raw), batch=scope)


def document_bytes(doc):
    require(
        isinstance(doc, dict)
        and isinstance(doc.get("text"), str)
        and doc.get("format") in ("text", "hex", "crlf"),
        "format",
        "编辑内容的格式无效。",
    )
    text = doc["text"]
    if doc["format"] == "hex":
        try:
            data = bytes.fromhex(text)
        except ValueError:
            raise Fault("hex", "请按两个十六进制字符一组填写数据。") from None
    else:
        if doc["format"] == "crlf":
            text = text.replace("\r\n", "\n").replace("\n", "\r\n")
        data = text.encode("utf8")
    require(len(data) <= MAX_EDIT, "large", "内置编辑器支持不超过 2 MiB 的文件。")
    return data


def is_link(path):
    return path.is_symlink() or bool(
        getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def fingerprint(path):
    st = path.stat()
    return st.st_size, st.st_mtime_ns, st.st_dev, st.st_ino


@dataclass(frozen=True)
class Candidate:
    root: Path
    member: str
    size: int
    key: str
    fingerprint: tuple
    archive: bool
    batch: str = ""
    original_name: str = ""
    label: str = ""

    def public(self):
        return dict(
            key=self.key,
            name=self.original_name or self.member.split("/")[-1],
            label=self.label or self.member,
            size=self.size,
            editable=self.size <= MAX_EDIT,
        )

    def path(self):
        return self.root if self.archive else inside(self.root, self.member)

    @contextmanager
    def opened(self):
        src = self.path()
        require(
            not is_link(src) and fingerprint(src) == self.fingerprint,
            "file_change",
            "来源已被修改或替换，请重新选择。",
        )
        try:
            if self.archive:
                with zipfile.ZipFile(src) as z, z.open(self.member) as f:
                    yield f
            else:
                with src.open("rb") as f:
                    yield f
        except BAD_ARCHIVE as e:
            raise Fault("badzip", "压缩包损坏或格式不受支持。") from e

    def document(self):
        require(self.size <= MAX_EDIT, "large", "大于 2 MiB 的文件请使用外部编辑器。")
        with self.opened() as f:
            raw = f.read(MAX_EDIT + 1)
        require(len(raw) == self.size, "size", "来源文件不完整。")
        return read_document(raw, self.key)

    def inspect(self, destination=None):
        h = hashlib.sha256()
        count = 0
        with self.opened() as src:
            while block := src.read(1024 * 1024):
                count += len(block)
                require(count <= self.size, "size", "来源文件长度发生变化。")
                h.update(block)
                if destination:
                    destination.write(block)
        require(count == self.size, "size", "来源文件不完整。")
        return h.hexdigest()


def catalog(path, kind):
    path = Path(path).absolute()
    require(path.exists() and not is_link(path), "source", "来源文件不存在，或指向链接。")
    out = {}
    seen = set()

    def add(root, relative, size, finger, archive=False):
        require(len(out) < MAX_ENTRIES, "count", "所选目录中的文件过多，请选择更小的目录。")
        require(0 <= size <= MAX_FILE, "size", "单个文件大小超过 2 GiB。", relative)
        require(relative.casefold() not in seen, "duplicate", "存在重复的来源文件名。")
        key = uuid.uuid4().hex
        out[key] = Candidate(root, relative, size, key, finger, archive)
        seen.add(relative.casefold())

    if kind == "folder":
        require(path.is_dir(), "folder", "请选择存档文件夹。")
        require(
            not (path / "xbox-transfer.json").exists()
            and not ((path / "backup.json").exists() and (path / "title_metadata.json").exists()),
            "package",
            "请选择导入备份目录以校验游戏信息。",
        )

        def fail(error):
            raise error

        for parent, dirs, files in os.walk(path, followlinks=False, onerror=fail):
            root = Path(parent)
            for name in dirs + files:
                require(not is_link(root / name), "link", "来源目录含有链接或目录联接。")
            for name in sorted(files, key=str.casefold):
                item = root / name
                require(item.is_file(), "source", "来源不是普通文件。")
                base = fingerprint(item)
                add(path, item.relative_to(path).as_posix(), base[0], base)
    elif kind == "zip":
        finger = fingerprint(path)
        try:
            with zipfile.ZipFile(path) as z:
                count = 0
                require(len(z.infolist()) <= MAX_ENTRIES, "count", "压缩包内的文件过多。")
                for info in z.infolist():
                    name = info.filename.rstrip("/")
                    require(
                        name
                        and info.orig_filename == info.filename
                        and not PureWindowsPath(name).drive
                        and "\\" not in name
                        and ":" not in name
                        and not any(
                            x in ("", "..", ".") or x.endswith((" ", ".")) or PureWindowsPath(x).is_reserved()
                            for x in name.split("/")
                        ),
                        "zipentry",
                        "压缩包包含无效路径。",
                    )
                    require(
                        not info.flag_bits & 1 and not stat.S_ISLNK(info.external_attr >> 16),
                        "zipentry",
                        "不支持加密项或链接。",
                    )
                    if info.is_dir():
                        continue
                    require(
                        name.casefold() != "xbox-transfer.json"
                        and not (name.casefold() == "backup.json" and "title_metadata.json" in z.namelist()),
                        "package",
                        "请在游戏的备份页导入此 Xbox Save Transfer 备份包。",
                    )
                    count += info.file_size
                    require(count <= 16 * 1024**3, "size", "解压后的数据超过 16 GiB。")
                    add(path, name, info.file_size, finger, True)
        except BAD_ARCHIVE as e:
            raise Fault("badzip", "压缩包损坏或格式不受支持。") from e
    else:
        require(kind == "file" and path.is_file(), "source", "请选择存档文件。")
        finger = fingerprint(path)
        add(path.parent, path.name, finger[0], finger)
    require(out, "empty", "没有可以处理的文件。")
    return dict(sorted(out.items(), key=lambda row: row[1].member.casefold()))


class Sources:
    def __init__(self):
        self.items = {}
        self.change = None

    def choose(self, path, kind):
        items = catalog(path, kind)
        self.items, self.change = items, None
        return [i.public() for i in items.values()]

    def item(self, key):
        require(key in self.items, "source", "来源已过期，请重新选择文件。")
        return self.items[key]

    def downloaded(self, root, batch):
        from .workspace import location

        items = {}
        for name, slot in batch["slots"].items():
            for i, row in enumerate(slot["files"]):
                path = location(root, slot, i, True)
                stamp = fingerprint(path)
                key = uuid.uuid4().hex
                title = name + " · " + row["name"]
                items[key] = Candidate(
                    root,
                    path.relative_to(root).as_posix(),
                    stamp[0],
                    key,
                    stamp,
                    False,
                    batch["uid"],
                    row["name"],
                    title,
                )
        self.items, self.change = items, None
        return [v.public() for v in items.values()]

    def preview(self, game, batch, container, name, target, key):
        src = self.item(key)
        self.change = None
        require(not src.batch or src.batch == batch, "batch", "当前批次已经切换。")
        require(src.path().resolve() != target.resolve(), "same", "来源和目标是同一个文件。")
        digest = src.inspect()
        current = file_sha(target)
        require(digest != current, "same", "来源与当前编辑副本的内容完全相同。")
        self.change = dict(
            token=uuid.uuid4().hex,
            game=game,
            batch=batch,
            container=container,
            name=name,
            source=key,
            sha=digest,
            expected=current,
            size=src.size,
            prior=target.stat().st_size,
        )
        return self.change.copy()

    def place(self, target, token, game, batch, confirmed):
        plan = self.change
        require(
            plan
            and confirmed is True
            and token == plan["token"]
            and game == plan["game"]
            and batch == plan["batch"],
            "place",
            "本次放入尚未确认或目标已更改。",
        )
        self.change = None
        src = self.item(plan["source"])
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".place-", delete=False) as f:
            temp = Path(f.name)
        try:
            with temp.open("wb") as f:
                require(src.inspect(f) == plan["sha"], "source_changed", "来源已更改，请重新预览。")
                f.flush()
                os.fsync(f.fileno())
            require(file_sha(target) == plan["expected"], "target_changed", "本地副本已更改，请重新预览。")
            replace_ready(temp, target)
        finally:
            temp.unlink(missing_ok=True)
        return plan
