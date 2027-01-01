from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from . import __version__
from .model import Fault, replace_ready, require

PROJECT = "LotteWS/Xbox-Save-Transfer"
RELEASES = "https://github.com/" + PROJECT + "/releases"
LATEST = "https://api.github.com/repos/" + PROJECT + "/releases/latest"
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "Xbox-Save-Transfer/" + __version__.replace(" ", "")}


def edition(value):
    m = re.fullmatch(r"(?i)(?:mark[ _.-]*|v)?(\d{1,6}(?:\.\d{1,6}){0,3})", str(value))
    if not m:
        return ()
    parts = tuple(int(n) for n in m[1].split("."))
    return parts + (0,) * (4 - len(parts))


@dataclass(frozen=True)
class Release:
    tag: str
    name: str
    url: str
    size: int
    digest: str

    @property
    def page(self):
        return RELEASES + "/tag/" + self.tag

    def public(self):
        return dict(tag=self.tag, filename=self.name, version="Mark " + re.sub(r"(?i)^(mark[_.-]*|v)", "", self.tag))


def select_release(info, installed):
    tag = info.get("tag_name", "")
    if (
        info.get("draft") or info.get("prerelease") or not isinstance(tag, str)
        or " " in tag or edition(tag) <= edition(__version__)
    ):
        return None
    choices = {}
    for asset in info.get("assets", []):
        name = asset.get("name", "")
        if not re.fullmatch(r"Xbox-Save-Transfer-[A-Za-z0-9_.-]+\.(?:zip|exe)", name, re.I):
            continue
        portable = name.lower().endswith(".zip") and "portable" in name.lower()
        setup = name.lower().endswith("setup.exe")
        if not (portable or setup) or asset.get("state") != "uploaded":
            continue
        size, digest = asset.get("size"), asset.get("digest") or ""
        url = RELEASES + "/download/" + tag + "/" + name
        if asset.get("browser_download_url") != url or not isinstance(size, int) or size <= 0:
            continue
        if digest and not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
            continue
        choices[setup] = Release(tag, name, url, size, digest.lower())
    return choices.get(installed) or choices.get(not installed)


def latest():
    try:
        result = httpx.get(LATEST, timeout=8, headers=HEADERS, follow_redirects=False)
        result.raise_for_status()
        installed = getattr(sys, "frozen", False) and any(Path(sys.executable).parent.glob("unins*.exe"))
        return select_release(result.json(), installed)
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, OSError):
        return None


def download(release, destination, progress):
    require(destination.suffix.lower() == Path(release.name).suffix.lower(), "extension", "请保留更新包原有的文件扩展名。")
    temp = None
    try:
        with httpx.Client(timeout=40, follow_redirects=False) as client:
            req = client.build_request("GET", release.url, headers={"Accept-Encoding": "identity"})
            for _ in range(5):
                url = urlsplit(str(req.url))
                require(
                    url.scheme == "https" and url.netloc in {
                        "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com",
                        "github-releases.githubusercontent.com"
                    }, "update_host", "更新包下载地址无效。",
                )
                with client.stream("GET", req.url, headers={"Accept-Encoding": "identity"}) as reply:
                    if reply.next_request:
                        req = reply.next_request
                        continue
                    reply.raise_for_status()
                    with tempfile.NamedTemporaryFile(delete=False, dir=destination.parent, prefix=".xst-") as out:
                        temp = Path(out.name)
                        total = 0
                        digest = hashlib.sha256()
                        for chunk in reply.iter_bytes(256 * 1024):
                            total += len(chunk)
                            require(total <= release.size, "size", "更新包大小不符。")
                            digest.update(chunk)
                            out.write(chunk)
                            progress(f"{release.name} · {total * 100 // release.size}%")
                        out.flush()
                        os.fsync(out.fileno())
                    require(total == release.size, "size", "更新包大小不符。")
                    require(not release.digest or release.digest == "sha256:" + digest.hexdigest(),
                            "digest", "更新包校验失败。")
                    replace_ready(temp, destination)
                    return str(destination)
        raise Fault("redirect", "更新包下载地址无效。")
    except httpx.HTTPError as error:
        raise Fault("download", "下载更新失败，请检查网络或前往发布页面。", type(error).__name__) from None
    finally:
        if temp:
            temp.unlink(missing_ok=True)
