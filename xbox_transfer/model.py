from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath


class Fault(Exception):
    def __init__(self, code: str, message: str, detail: str = "", *, retry=False):
        super().__init__(message)
        self.code, self.detail, self.retry = code, str(detail), retry

    def at(self, where: str):
        return Fault(self.code, str(self), "\n".join(filter(None, (where, self.detail))), retry=self.retry)

    def public(self):
        return {"code": self.code, "message": str(self), "detail": self.detail}


def require(ok, code, message, detail=""):
    if not ok:
        raise Fault(code, message, detail)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + uuid.uuid4().hex[:6]


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(
        "utf8"
    )


def sha(data: bytes):
    return hashlib.sha256(data).hexdigest()


def file_sha(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atomic(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(delete=False, dir=path.parent, prefix=".ws-") as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        replace_ready(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def replace_ready(source, destination):
    for wait in (0, 0.025, 0.065, 0.15, 0.35):
        if wait:
            time.sleep(wait)
        try:
            os.replace(source, destination)
            return
        except PermissionError as exc:
            if wait == 0.35 or getattr(exc, "winerror", None) not in {5, 32, 33}:
                raise


def save(path, data):
    atomic(Path(path), encode(data))


def read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise Fault("read", "无法读取记录，文件可能不完整或没有访问权限。", str(path)) from e


def slug(name, length=38):
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", str(name)).strip(" .")[:length].rstrip(" .") or "_"
    if re.match(r"(?i)^(?:con|aux|prn|nul|com[0-9¹²³]|lpt[0-9¹²³])(?:\.|$)", s):
        s = "_" + s
    return s


def inside(root: Path, relative: str):
    require(
        isinstance(relative, str)
        and relative
        and "\\" not in relative
        and ":" not in relative
        and all(
            s
            and s not in (".", "..")
            and not s.endswith((" ", "."))
            and not re.search(r'[<>|?*"\x00-\x1f]', s)
            and not PureWindowsPath(s).is_reserved()
            for s in relative.split("/")
        ),
        "path",
        "备份中含有无效路径。",
    )
    p = root
    for part in relative.split("/"):
        p = p / part
        if p.is_symlink() or (
            p.exists() and getattr(p.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise Fault("link", "备份内不允许使用链接或联接目录。")
    require(p.resolve().is_relative_to(root.resolve()), "outside", "目标超出了当前备份目录。")
    return p


def _first(d, *names):
    return next((str(d[k]).strip() for k in names if d.get(k) is not None and str(d[k]).strip()), "")


@dataclass(frozen=True)
class Game:
    env: str
    user: str
    title: str
    scid: str
    pfn: str
    name: str
    picture: str = ""
    product: str = ""
    devices: tuple = ()
    last: str = ""
    publisher: str = ""
    minutes: int = 0
    backdrop: str = ""
    poster: str = ""
    genre: str = ""
    released: str = ""
    synopsis: str = ""

    def __post_init__(self):
        require(
            all(isinstance(x, str) for x in (self.env, self.user, self.title, self.name, self.scid, self.pfn))
            and self.env in ("xbox", "demo")
            and re.fullmatch(r"[0-9]{1,22}", self.user)
            and re.fullmatch(r"[0-9]{1,15}", self.title)
            and self.name,
            "identity",
            "缺少有效的账号或游戏标识。",
        )

    @property
    def scope(self):
        return (self.env, self.user, self.title, self.scid.lower(), self.pfn.casefold())

    @property
    def key(self):
        return sha(encode(self.scope))[:32]

    @property
    def account(self):
        return sha(encode(self.scope[:2]))[:14]

    @property
    def ready(self):
        try:
            return bool(uuid.UUID(self.scid).int and re.fullmatch(r"[a-zA-Z0-9.-]+_[a-zA-Z0-9]+", self.pfn))
        except (ValueError, TypeError, AttributeError):
            return False

    def target(self):
        require(self.ready, "metadata", "该游戏缺少有效的 SCID 或包系列名称。可从你自己的游戏元数据补充。")
        return dict(
            xuid=self.user, title_id=self.title, scid=str(uuid.UUID(self.scid)), pfn=self.pfn, name=self.name
        )

    def json(self):
        return asdict(self)

    def identity(self):
        return {k: getattr(self, k) for k in ("env", "user", "title", "scid", "pfn", "name")}

    @classmethod
    def parse(cls, content):
        require(isinstance(content, dict), "game", "游戏信息不完整。")
        try:
            return cls(**{**content, "devices": tuple(content.get("devices") or ())})
        except (TypeError, ValueError) as exc:
            raise Fault("game", "无法识别备份中的游戏信息。") from exc

    @classmethod
    def titlehub(cls, raw, user, env="xbox"):
        d = raw.get("detail") or {}
        if not isinstance(d, dict):
            d = {}
        title = _first(raw, "titleId", "title_id")
        scid = _first(raw, "scid", "serviceConfigId", "service_config_id")
        try:
            scid = str(uuid.UUID(scid))
        except ValueError:
            scid = ""

        def sequence(parent, key):
            rows = parent.get(key)
            return rows if isinstance(rows, list) else []

        avail = [
            v.get("ProductId")
            for v in sequence(d, "availabilities")
            if isinstance(v, dict) and v.get("ProductId")
        ]
        product = (
            _first(raw, "productId", "storeId")
            or _first(d, "productId", "storeId")
            or (str(avail[0]) if avail else "")
        )
        images = {
            v["type"]: v["url"]
            for v in sequence(raw, "images")
            if isinstance(v, dict)
            and isinstance(v.get("type"), str)
            and isinstance(v.get("url"), str)
            and v["url"]
        }

        def picture(*roles):
            return next((images[role] for role in roles if role in images), "")

        if not re.fullmatch(r"(?i)[a-z0-9]{12}", product):
            product = ""
        history = raw.get("titleHistory") or {}
        if not isinstance(history, dict):
            history = {}
        devices = raw.get("devices")
        minutes = _first(history, "minutesPlayed", "totalMinutesPlayed")
        return cls(
            env,
            str(user),
            title,
            scid,
            _first(raw, "pfn", "packageFamilyName"),
            _first(raw, "name", "titleName") or title,
            _first(raw, "displayImage", "imageUrl", "image", "displayImageUrl")
            or picture("Tile", "FeaturePromotionalSquareArt", "BoxArt"),
            product.upper(),
            tuple(map(str, devices)) if isinstance(devices, list) else (),
            _first(history, "lastTimePlayed", "lastPlayed") or _first(raw, "lastTimePlayed"),
            _first(d, "publisherName", "publisher") or _first(raw, "publisherName"),
            int(minutes) if minutes.isdecimal() and len(minutes) <= 15 else 0,
            picture("SuperHeroArt", "Hero", "TitledHeroArt", "Screenshot", "BrandedKeyArt"),
            picture("Poster", "BoxArt", "BrandedKeyArt"),
            " · ".join(str(t) for t in sequence(d, "genres") if isinstance(t, str))[:128],
            _first(d, "releaseDate"),
            _first(d, "shortDescription", "description")[:800],
        )


@dataclass(frozen=True)
class Part:
    name: str
    ref: str
    size: int | None = None

    @classmethod
    def of(cls, name, ref, size=None):
        require(
            isinstance(name, str) and name and isinstance(ref, str), "blob", "存档文件缺少文件名或云端标识。"
        )
        raw, sep, kind = ref.partition(",")
        try:
            ident = str(uuid.UUID(raw))
        except ValueError as e:
            raise Fault("ref", "无效的云文件标识。", name) from e
        require(not sep or kind.lower() == "binary", "kind", "无法识别云文件的类型。", name)
        require(size is None or (type(size) is int and size >= 0), "size", "云文件大小无效。", name)
        return cls(name, ident, size)


@dataclass(frozen=True)
class Manifest:
    etag: str
    raw: dict

    @property
    def parts(self):
        require(isinstance(self.raw, dict), "manifest", "无法识别云端容器清单。")
        obj = self.raw.get("atoms", self.raw.get("Atoms"))
        if isinstance(obj, dict):
            items = [Part.of(k, v) for k, v in sorted(obj.items())]
        elif isinstance(obj, list) and all(isinstance(x, dict) for x in obj):
            items = [
                Part.of(
                    v.get("name", v.get("Name")), v.get("atom", v.get("Atom")), v.get("size", v.get("Size"))
                )
                for v in obj
            ]
        else:
            raise Fault("manifest", "无法识别云端容器里的文件列表。")
        require(len({x.name for x in items}) == len(items), "duplicate", "容器中存在重名文件。")
        return items

    @property
    def refs(self):
        return {p.name: p.ref for p in self.parts}

    @property
    def version(self):
        return sha(encode([self.etag, self.raw]))


@dataclass(frozen=True)
class Slot:
    id: str
    display: str
    cloud_time: str
    version: str
    etag: str
    parts: tuple[Part, ...]
    error: str = ""

    @classmethod
    def of(cls, entry, manifest=None, error=""):
        name = entry["fileName"]
        return cls(
            name,
            entry.get("displayName") or name,
            entry.get("clientFileTime") or entry.get("lastModified") or "",
            manifest.version if manifest else "",
            manifest.etag if manifest else "",
            tuple(manifest.parts) if manifest else (),
            error,
        )

    def public(self):
        return dict(
            id=self.id,
            label=self.display,
            time=self.cloud_time,
            error=self.error,
            size=sum(p.size for p in self.parts)
            if self.parts and all(p.size is not None for p in self.parts)
            else None,
            files=[dict(name=p.name, size=p.size) for p in self.parts],
            writable=bool(self.etag) and self.id.lower().endswith(",savedgame"),
        )
