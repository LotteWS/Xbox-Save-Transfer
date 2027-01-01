from __future__ import annotations

import base64
import hashlib
import re
import uuid
from urllib.parse import quote, urlencode, urlsplit

import httpx

from .gateway import Pipe, checked, pages
from .model import Fault, Game, Manifest, encode, now, require


def azure_endpoint(value: str):
    try:
        u = urlsplit(value)
        safe = (
            u.scheme == "https"
            and not u.username
            and not u.password
            and not u.fragment
            and re.fullmatch(r"[a-z0-9]{3,24}\.blob\.core\.windows\.net", u.netloc)
            and u.path not in ("", "/")
            and not re.search(r"[\s\\]", value)
        )
    except (ValueError, TypeError):
        safe = False
    require(safe, "blob_host", "云端给出的文件上传地址不符合预期，未发送存档。")
    return value


class XboxCloud:
    def __init__(self, game: Game, session=None):
        require(game.env == "xbox" and game.ready, "metadata", "当前游戏缺少云存储信息。")
        self.game = game
        self.pipe = session or Pipe.connect(game)
        if self.pipe.user != game.user:
            self.pipe.close()
            raise Fault("account", "当前账号与已选择的游戏不一致。")
        self.root = (
            f"https://titlestorage.xboxlive.com/connectedstorage/users/xuid({game.user})/scids/{game.scid}"
        )
        self.lock = None

    def close(self):
        self.pipe.close()

    def call(self, verb, path, stage, *, payload=None, extra=None, statuses=(200,)):
        fields = {
            "x-xbl-contract-version": "107",
            "x-xbl-pfn": self.game.pfn,
            "accept": "application/json, */*",
            "accept-encoding": "identity",
            "accept-language": "en-US",
            "ms-cv": base64.b64encode(uuid.uuid4().bytes).decode().rstrip("=") + ".0",
        }
        if self.lock:
            fields["x-xbl-lock-ext"] = self.lock
        fields.update(extra or {})
        if payload is not None:
            fields["content-type"] = "application/json"
        data = encode(payload) if payload is not None else b""
        return checked(
            lambda: self.pipe.request(verb, self.root + path, fields, data),
            statuses,
            stage,
            readonly=verb == "GET",
        )

    def entries(self, *, display=False):
        self.storage_absent = False

        def get_page(continuation):
            q = dict(maxItems=100)
            if continuation:
                q["continuationToken"] = continuation
            allow_absent = display and not continuation
            reply = self.call(
                "GET",
                "?" + urlencode(q),
                "ListContainers · 列举云存档",
                statuses=(200, 404) if allow_absent else (200,),
            )
            if reply.status == 404:
                try:
                    error = reply.unpack()
                except Fault:
                    error = {}
                if error.get("source") == "TitleStorage" and str(error.get("code")) == "2005":
                    self.storage_absent = True
                    return {"blobs": []}
                raise Fault("http_404", "未找到对应的云存档资源。", "ListContainers · HTTP 404")
            return reply.unpack()

        items = {}
        for page in pages(get_page):
            sequence = page.get("blobs")
            require(isinstance(sequence, list), "index", "云存档列表格式异常。")
            for entry in sequence:
                name = entry.get("fileName") if isinstance(entry, dict) else None
                require(
                    isinstance(name, str) and name and name not in items,
                    "index",
                    "云端目录存在重复或空的容器名。",
                )
                items[name] = entry
        return items

    def manifest(self, name, hint=""):
        require(name not in {".", "..", ""}, "name", "无法识别存档容器名。")
        r = self.call("GET", "/" + quote(name, safe=",-_."), "ReadManifest · 读取容器 · " + name)
        return Manifest(r.headers.get("etag") or hint, r.unpack())

    def content(self, part):
        r = self.call("GET", f"/{part.ref.upper()},binary", "DownloadAtom · 下载文件 · " + part.name)
        require(
            part.size is None or len(r.data) == part.size, "size", "文件大小与云端清单不一致。", part.name
        )
        return r.data

    def acquire(self):
        require(not self.lock, "lock", "已有上传任务。")
        self.lock = base64.b64encode(uuid.uuid4().bytes).decode()
        try:
            self.call(
                "PUT",
                "/lock?" + urlencode({"friendlyName": "Xbox Save Transfer"}),
                "申请云存档写入锁",
                extra={"x-xbl-lock-ver": "1"},
                statuses=(200, 201),
            )
        except BaseException:
            self.lock = None
            raise

    def release(self, attempted):
        try:
            self.call(
                "DELETE",
                "/lock?newSavesUploaded=" + str(bool(attempted)).lower(),
                "释放云存档写入锁",
                statuses=(200, 204),
            )
        finally:
            self.lock = None

    def upload(self, ident, path, progress, *, expected=None):
        require(self.lock, "lock", "尚未锁定云存档。")
        size = path.stat().st_size
        point = "/atoms/" + str(uuid.UUID(ident)).upper()
        response = self.call(
            "POST", point, "申请文件上传地址", payload={"size": size}, statuses=(200, 201)
        ).unpack()
        to = azure_endpoint(response.get("blobUri") or response.get("BlobUri") or "")
        ids = []
        written = 0
        digest = hashlib.sha256()
        with (
            httpx.Client(timeout=60, follow_redirects=False, trust_env=False) as client,
            path.open("rb") as f,
        ):
            while data := f.read(4 * 1024 * 1024):
                key = base64.b64encode(len(ids).to_bytes(4, "little")).decode()
                url = to + ("&" if "?" in to else "?") + urlencode({"comp": "block", "blockid": key})
                try:
                    reply = client.put(
                        url,
                        content=data,
                        headers={"x-ms-blob-type": "BlockBlob", "Content-Type": "application/octet-stream"},
                    )
                except httpx.HTTPError as e:
                    raise Fault("block", "发送文件块失败，尚未提交该容器。", type(e).__name__) from None
                require(
                    reply.status_code in (200, 201),
                    "block",
                    "文件块被存储服务拒绝。",
                    f"HTTP {reply.status_code}",
                )
                ids.append(key)
                written += len(data)
                digest.update(data)
                progress(f.tell(), size)
        require(
            written == size and (expected is None or digest.hexdigest() == expected),
            "tamper",
            "发送内容与预览不同，已停止。",
        )
        self.call(
            "POST",
            point + "?commit=true",
            "提交云文件",
            payload={"blockIds": ids, "size": size},
            statuses=(200, 201, 204),
        )

    def publish(self, entry, refs, etag):
        name = entry["fileName"]
        require(
            self.lock and name.lower().endswith(",savedgame") and etag,
            "type",
            "该容器不支持受版本保护的写回。",
        )
        base = name.rsplit(",", 1)[0]
        require(base not in ("", ".", ".."), "type", "该容器名不能用于写回。")
        path = (
            "/savedgames/"
            + quote(base, safe="")
            + "?"
            + urlencode(dict(clientFileTime=now(), displayName=entry.get("displayName") or base))
        )
        self.call(
            "PUT",
            path,
            "写回容器 · " + name,
            extra={"if-match": etag},
            statuses=(200, 201, 204),
            payload={"atoms": [{"name": k, "atom": v.upper()} for k, v in refs.items()]},
        )

    def store_container(self, base, refs, *, version="", file_time="", display=""):
        require(self.lock, "lock", "尚未锁定云存档。")
        target = container_path(base)
        args = {"clientFileTime": file_time or now()}
        if display:
            args["displayName"] = display
        guard = {"if-match": version} if version else {"if-none-match": "*"}
        require(version != "*", "version", "请刷新后重新选择存档。")
        return self.call(
            "PUT", target + "?" + urlencode(args), "写回容器 · " + base,
            extra=guard, statuses=(200, 201, 204),
            payload={"atoms": [{"name": name, "atom": str(uuid.UUID(ref)).upper()} for name, ref in refs.items()]},
        )

    def remove_container(self, base, version):
        require(self.lock and version and version != "*", "version", "请刷新后重新选择存档。")
        return self.call(
            "DELETE", container_path(base), "删除容器", extra={"if-match": version}, statuses=(200, 204)
        )

    def read_object(self, ident):
        r = self.call(
            "GET", "/" + str(uuid.UUID(ident)).upper() + ",binary", "读取上传文件", statuses=(200, 404, 410)
        )
        return r.data if r.status == 200 else None


def container_path(base):
    require(
        isinstance(base, str) and 0 < len(base) <= 256 and base == base.strip()
        and all(p and p not in (".", "..") for p in base.split("/"))
        and not re.search(r"[\x00-\x1f\x7f\\?#]", base),
        "container", "请填写有效的容器名称。",
    )
    return "/savedgames/" + quote(base, safe="")
