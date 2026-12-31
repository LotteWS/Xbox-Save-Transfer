from __future__ import annotations

import base64
import io
import json
import re
import threading
import time
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
from PIL import Image

from .model import Game, atomic, encode, sha

HOSTS = frozenset(
    (
        "store-images.s-microsoft.com",
        "images-eds-ssl.xboxlive.com",
        "images-eds.xboxlive.com",
        "images.xbox.com",
        "compass-ssl.xbox.com",
        "xboxwire.thesourcemediaassets.com",
        "shared.akamai.steamstatic.com",
    )
)
MAX_BYTES = 14 * 1024 * 1024
CATALOG = "https://displaycatalog.mp.microsoft.com/v7.0/products"
SIZES = {"tile": (448, 448), "hero": (1600, 900), "poster": (432, 648)}


def normalized(url):
    if not isinstance(url, str) or not url or len(url) > 10000:
        return ""
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https", "") or parsed.netloc.lower() not in HOSTS:
            return ""
        return urlunsplit(("https", parsed.netloc.lower(), parsed.path, parsed.query, ""))
    except ValueError:
        return ""


def catalog_art(product: str, client, title=""):
    query = {"market": "US", "languages": "zh-cn,en-us"}
    if re.fullmatch("[A-Z0-9]{12}", product):
        url = CATALOG
        query["bigIds"] = product
    elif re.fullmatch("[0-9]{1,10}", title):
        url = CATALOG + "/lookup"
        query.update(alternateId="XboxTitleId", value=title)
    else:
        return {}
    reply = client.get(url, params=query)
    if reply.status_code != 200:
        return {}
    products = reply.json().get("Products") or []
    if not product and len(products) != 1:
        return {}
    for entry in products:
        if product and entry.get("ProductId") != product:
            continue
        variants = {}
        for lang in entry.get("LocalizedProperties") or []:
            for record in lang.get("Images", []):
                url = normalized(record.get("Uri"))
                if url:
                    variants.setdefault(record.get("ImagePurpose"), url)
        return variants
    return {}


def title_key(name):
    stripped = re.sub("[®™©]", "", name)
    return " ".join(unicodedata.normalize("NFKC", stripped).casefold().split())


def pc_art(name, client):
    if not 2 <= len(name) <= 140:
        return {}
    r = client.get(
        "https://store.steampowered.com/api/storesearch/", params={"term": name, "l": "english", "cc": "US"}
    )
    if r.status_code != 200:
        return {}
    hits = [
        x
        for x in r.json().get("items", [])
        if x.get("type") == "app"
        and title_key(x.get("name", "")) == title_key(name)
        and x.get("platforms", {}).get("windows")
    ]
    if len(hits) != 1 or not isinstance(hits[0].get("id"), int):
        return {}
    app = hits[0]["id"]
    query = dict(
        ids=[dict(appid=app)],
        context=dict(language="english", country_code="US", steam_realm=1),
        data_request=dict(include_assets=True),
    )
    r = client.get(
        "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/",
        params={"input_json": json.dumps(query, separators=(",", ":"))},
    )
    if r.status_code != 200:
        return {}
    entries = r.json().get("response", {}).get("store_items") or []
    if (
        len(entries) != 1
        or entries[0].get("appid") != app
        or title_key(entries[0].get("name", "")) != title_key(name)
    ):
        return {}
    assets = entries[0].get("assets") or {}
    variants = {}
    for out, fields in {
        "Tile": ["library_capsule", "main_capsule"],
        "Hero": ["library_hero", "main_capsule", "header"],
        "Poster": ["library_capsule", "main_capsule"],
    }.items():
        for field in fields:
            leaf = assets.get(field, "")
            if re.fullmatch(r"(?:[0-9a-f]{24,64}/)?[A-Za-z_0-9-]+\.(?:jpg|png|webp)", leaf):
                variants[out] = (
                    f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{app}/{leaf}"
                )
                break
    return variants


def lutris_art(name, client):
    if not 2 <= len(name) <= 140:
        return {}
    r = client.get("https://lutris.net/api/games", params={"search": name})
    if r.status_code != 200:
        return {}
    page = r.json()
    entries = page.get("results") or []
    if page.get("next") or page.get("count") != len(entries):
        return {}
    hits = [
        item
        for item in entries
        if title_key(item.get("name", "")) == title_key(name)
        and any(platform.get("name") == "Windows" for platform in (item.get("platforms") or []))
    ]
    if len(hits) != 1:
        return {}
    item = hits[0]
    cover = item.get("coverart") or ""
    banner = item.get("banner_url") or ""
    images = {}
    if re.fullmatch(r"https://lutris\.net/media/igdb/cover_big/[A-Za-z0-9_-]+\.(?:jpg|png|webp)", cover):
        images.update(Tile=cover, Poster=cover)
    slug = item.get("slug") or ""
    if re.fullmatch("[a-z0-9-]+", slug) and banner == f"https://lutris.net/games/banner/{slug}.jpg":
        images.update(Hero=banner)
    return images


def scaled(data, role):
    with Image.open(io.BytesIO(data)) as im:
        if im.format not in ("PNG", "JPEG", "WEBP", "GIF", "AVIF") or im.width * im.height > 24000000:
            return b""
        im.thumbnail((128, 128) if role == "avatar" else SIZES[role], Image.Resampling.LANCZOS)
        out = io.BytesIO()
        im.convert("RGBA" if im.has_transparency_data else "RGB").save(
            out, format="WEBP", quality=89, method=3
        )
        return out.getvalue()


class Covers:
    def __init__(self, directory: Path):
        self.directory = directory
        self.client = httpx.Client(
            timeout=httpx.Timeout(10, connect=5),
            follow_redirects=False,
            trust_env=False,
            limits=httpx.Limits(max_connections=6, max_keepalive_connections=4),
        )
        self.products = {}
        self.generation = 0
        self.fresh = {}
        self.unavailable = {}
        self.failures = {}
        self.locks = [threading.Lock() for _ in range(19)]
        self.lookups = [threading.Lock() for _ in range(37)]

    def _get(self, url):
        with self.client.stream(
            "GET", url, headers={"Accept": "image/webp,image/jpeg,image/png,image/*"}
        ) as r:
            if r.status_code != 200 or not r.headers.get("Content-Type", "").lower().startswith("image/"):
                return b""
            data = bytearray()
            for chunk in r.iter_bytes(65536):
                if len(data) + len(chunk) > MAX_BYTES:
                    return b""
                data.extend(chunk)
            return bytes(data)

    def avatar(self, user, url):
        if not user:
            return ""
        source = normalized(url)
        if source and urlsplit(source).hostname not in {
            "images-eds-ssl.xboxlive.com",
            "images-eds.xboxlive.com",
            "images.xbox.com",
        }:
            source = ""
        data = b""
        if source:
            try:
                data = scaled(self._get(source), "avatar")
            except (ValueError, OSError, httpx.HTTPError, Image.DecompressionBombError):
                pass
        return "data:image/webp;base64," + base64.b64encode(data).decode("ascii") if data else ""

    def _load(self, game, role, enumerated):
        primary = normalized({"hero": game.backdrop, "tile": game.picture, "poster": game.poster}[role])
        if primary:
            yield primary
        pc = enumerated and "Win32" in game.devices and not game.product
        if game.product or game.title:
            key = (game.title, game.product, game.name if pc else "")
            with self.lookups[int(game.title) % len(self.lookups)]:
                last, listing = self.products.get(key, (0, None))
                if listing is None or (not listing and time.monotonic() - last > 300):
                    errors = (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError)
                    try:
                        listing = catalog_art(game.product, self.client, game.title)
                    except errors:
                        listing = {}
                    if not listing and pc:
                        for source in (pc_art, lutris_art):
                            try:
                                listing = source(game.name, self.client)
                            except errors:
                                listing = {}
                            if listing:
                                break
                    self.products[key] = (time.monotonic(), listing)
            choices = {
                "hero": ("SuperHeroArt", "Hero", "TitledHeroArt", "Screenshot"),
                "tile": ("Tile", "FeaturePromotionalSquareArt", "BoxArt", "Poster"),
                "poster": ("Poster", "BoxArt", "BrandedKeyArt"),
            }
            for name in choices[role]:
                if listing.get(name) and listing[name] != primary:
                    yield listing[name]
        fallback = normalized(game.picture)
        if fallback and fallback != primary:
            yield fallback

    def refresh(self):
        self.generation += 1
        self.products.clear()
        self.unavailable.clear()
        self.failures.clear()
        self.fresh.clear()

    @staticmethod
    def _cached(path):
        try:
            if not path.is_file() or not 16 <= path.stat().st_size < MAX_BYTES:
                return b""
            data = path.read_bytes()
        except OSError:
            return b""
        if (
            data[:4] == b"RIFF"
            and data[8:12] == b"WEBP"
            and int.from_bytes(data[4:8], "little") + 8 == len(data)
        ):
            return data
        return b""

    def get(self, game: Game, role="tile", *, enumerated=True, persist=True):
        if role not in SIZES:
            return ""
        identity = [role, game.title, game.product, game.picture, game.backdrop, game.poster]
        if not game.product and not game.picture:
            identity.extend([game.name, enumerated])
        source = sha(encode(identity))
        tag = game.key + "-" + role
        f = self.directory / (tag + ".webp")
        generation = self.generation
        with self.locks[int(game.key[:4], 16) % len(self.locks)]:
            cached = self._cached(f)
            fallback = cached or self._cached(self.directory / (source + ".webp"))
            known = self.fresh.get(tag)
            if fallback and (known == (generation, source) or (not generation and known is None)):
                self.fresh[tag] = (generation, source)
                return self._data(fallback)
            if self.unavailable.get(source, 0) > time.monotonic():
                return self._data(fallback)
            candidates = 0
            try:
                for url in self._load(game, role, enumerated):
                    candidates += 1
                    try:
                        raw = self._get(url)
                        data = scaled(raw, role) if raw else b""
                    except (httpx.HTTPError, OSError, ValueError, Image.DecompressionBombError):
                        continue
                    if data:
                        if persist and generation == self.generation:
                            try:
                                if data != cached:
                                    atomic(f, data)
                                self.fresh[tag] = (generation, source)
                            except OSError:
                                pass
                        return self._data(data)
            except (httpx.HTTPError, OSError, ValueError, KeyError, TypeError):
                pass
            if generation == self.generation:
                self.unavailable[source] = time.monotonic() + 180
                self.failures[game.key] = (
                    "图片请求或解码失败" if candidates else "目录未返回准确匹配的图片，或接口暂不可用"
                )
            return self._data(fallback)

    @staticmethod
    def _data(data):
        return "data:image/webp;base64," + base64.b64encode(data).decode("ascii") if data else ""

    def close(self):
        self.client.close()
