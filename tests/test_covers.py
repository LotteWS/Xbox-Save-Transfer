from __future__ import annotations

import base64
import io
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import httpx
import pytest
from PIL import Image

from xbox_transfer import covers
from xbox_transfer.covers import Covers, catalog_art, normalized, pc_art
from xbox_transfer.model import Game

PRODUCT = "1AB23CDE4567"
ART = "https://store-images.s-microsoft.com/assets/"
GAME = Game(
    "xbox",
    "12345678901234",
    "888",
    "008e4df2-abe5-4483-a587-669c835f3715",
    "Test.Family_abc",
    "Cloud Trails",
    product=PRODUCT,
)
PC = replace(GAME, product="", scid="", pfn="", devices=("Win32",))


def pixels():
    out = io.BytesIO()
    Image.new("RGB", (800, 460), "#6b83af").save(out, format="PNG")
    return out.getvalue()


def art():
    return httpx.Response(200, headers={"Content-Type": "image/png"}, content=pixels())


def product(identifier=PRODUCT):
    return dict(
        ProductId=identifier,
        LocalizedProperties=[
            {
                "Images": [
                    dict(ImagePurpose="Poster", Uri=ART + "poster"),
                    dict(ImagePurpose="SuperHeroArt", Uri=ART + "hero"),
                    dict(ImagePurpose="Tile", Uri=ART + "tile"),
                    dict(ImagePurpose="Tile", Uri=ART + "other"),
                ]
            }
        ],
    )


@pytest.fixture
def feed(tmp_path, monkeypatch):
    client = httpx.Client
    store = []
    calls = []

    def create(handler):
        def wrapped(request):
            calls.append(request)
            assert request.method == "GET"
            assert request.url.scheme == "https"
            assert not {"authorization", "x-xbl-pfn", "x-xbl-lock-ext"} & set(request.headers)
            for private in (GAME.user, GAME.pfn, GAME.scid):
                assert private not in str(request.url)
                assert private not in str(request.headers)
            return handler(request)

        def transport(**kwargs):
            assert not kwargs["follow_redirects"] and not kwargs["trust_env"]
            return client(transport=httpx.MockTransport(wrapped), **kwargs)

        monkeypatch.setattr(httpx, "Client", transport)
        service = Covers(tmp_path / "art")
        store.append(service)
        return service, calls

    yield create
    for service in store:
        service.close()


@pytest.mark.parametrize(
    "url",
    [
        "file:///C:/some.png",
        "https://images.xbox.com.evil.invalid/c",
        "//example.invalid/p",
        "https://127.0.0.1/c",
        "//user@images.xbox.com/c",
        "https://images.xbox.com:1234/file",
        "data:image/png;base64,YQ==",
        "",
        "javascript:alert(1)",
        None,
        123,
    ],
)
def test_only_known_public_image_hosts(url):
    assert not normalized(url)


def test_upgrade_known_http_image():
    assert normalized("http://images.xbox.com/a?sz=123#ignored") == "https://images.xbox.com/a?sz=123"
    assert normalized("//images.xbox.com/b") == "https://images.xbox.com/b"


def test_history_images_take_priority_and_cache_is_offline(feed):
    service, calls = feed(lambda _: art())
    game = replace(GAME, backdrop=ART + "hero", picture=ART + "square", poster=ART + "box")
    for role, path in [("hero", "hero"), ("tile", "square"), ("poster", "box")]:
        output = service.get(game, role)
        assert output.startswith("data:image/webp;base64,")
        img = Image.open(io.BytesIO(base64.b64decode(output.split(",", 1)[1])))
        assert (
            img.format == "WEBP"
            and img.width <= covers.SIZES[role][0]
            and img.height <= covers.SIZES[role][1]
        )
        assert str(calls[-1].url) == ART + path
    service.close()
    assert all(service.get(game, role) for role in covers.SIZES)
    assert len(calls) == 3
    assert not service.get(game, "other")


def test_catalog_product_id_and_role_choices(feed):
    def handler(req):
        if req.url.host == "displaycatalog.mp.microsoft.com":
            assert req.url.path.endswith("/products")
            assert req.url.params["bigIds"] == PRODUCT
            return httpx.Response(200, json={"Products": [product("WRONG"), product()]})
        return art()

    service, calls = feed(handler)
    for role in ("tile", "poster", "hero"):
        assert service.get(GAME, role)
        assert str(calls[-1].url) == ART + role
    assert len(calls) == 4


def test_catalog_multiple_products_by_title_ignored(feed):
    service, calls = feed(lambda _: httpx.Response(200, json={"Products": [product(), product("SECOND")]}))
    assert not catalog_art("", service.client, PC.title)
    assert calls[0].url.path.endswith("/products/lookup")
    assert calls[0].url.params["alternateId"] == "XboxTitleId"
    assert calls[0].url.params["value"] == PC.title


def test_title_id_success_without_store_id(feed):
    def handler(req):
        if req.url.host == "displaycatalog.mp.microsoft.com":
            assert req.url.params["value"] == PC.title
            return httpx.Response(200, json={"Products": [product()]})
        return art()

    s, calls = feed(handler)
    assert s.get(PC, "poster")
    assert len(calls) == 2 and str(calls[1].url) == ART + "poster"


def test_titlehub_image_failure_can_fall_back_to_catalog(feed):
    def handler(req):
        if req.url.path.endswith("bad"):
            return httpx.Response(302, headers={"Location": "https://invalid.invalid/file"})
        if req.url.host == "displaycatalog.mp.microsoft.com":
            return httpx.Response(200, json={"Products": [product()]})
        return art()

    s, calls = feed(handler)
    assert s.get(replace(GAME, picture=ART + "bad"))
    assert len(calls) == 3 and str(calls[-1].url) == ART + "tile"


def test_single_public_pc_name_and_asset_id_match(feed):
    def handler(req):
        if req.url.host == "displaycatalog.mp.microsoft.com":
            return httpx.Response(404)
        if req.url.host == "store.steampowered.com":
            assert req.url.params["term"] == PC.name
            return httpx.Response(
                200,
                json={
                    "items": [
                        dict(type="app", name="Cloud Trails 2", id=55, platforms={"windows": True}),
                        dict(type="app", name="CLOUD TRAILS®", id=44, platforms={"windows": True}),
                    ]
                },
            )
        if req.url.host == "api.steampowered.com":
            assert json.loads(req.url.params["input_json"])["ids"] == [{"appid": 44}]
            item = dict(
                appid=44, name=PC.name, assets=dict(library_capsule="box.jpg", library_hero="wide.png")
            )
            return httpx.Response(200, json={"response": {"store_items": [item]}})
        assert req.url.host == "shared.akamai.steamstatic.com"
        assert req.url.path.startswith("/store_item_assets/steam/apps/44/")
        return art()

    s, calls = feed(handler)
    assert s.get(PC, "hero") and calls[-1].url.path.endswith("/wide.png")
    assert s.get(PC, "poster") and calls[-1].url.path.endswith("/box.jpg")
    assert len(calls) == 5


@pytest.mark.parametrize(
    ("name", "windows", "n"),
    [("Cloud Trails II", True, 1), ("Cloud Trails", False, 1), ("Cloud Trails", True, 2)],
)
def test_ambiguous_pc_match_never_downloaded(feed, name, windows, n):
    def handler(req):
        assert req.url.host == "store.steampowered.com"
        return httpx.Response(
            200,
            json={
                "items": [dict(type="app", name=name, id=i, platforms={"windows": windows}) for i in range(n)]
            },
        )

    service, calls = feed(handler)
    assert not pc_art(PC.name, service.client)
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("game", "enumerated"), [(PC, False), (replace(PC, devices=("XboxOne",)), True), (GAME, True)]
)
def test_manual_metadata_and_console_titles_do_not_trigger_name_search(feed, game, enumerated):
    s, calls = feed(lambda _: httpx.Response(404))
    assert not s.get(game, "hero", enumerated=enumerated)
    assert not s.get(game, "hero", enumerated=enumerated)
    assert len(calls) == 1 and calls[0].url.host == "displaycatalog.mp.microsoft.com"
    assert game.key in s.failures


def test_oversize_and_non_image_responses_not_cached(feed, tmp_path, monkeypatch):
    monkeypatch.setattr(covers, "MAX_BYTES", 64)

    def handler(req):
        if req.url.host == "displaycatalog.mp.microsoft.com":
            return httpx.Response(503)
        if req.url.path.endswith("bad"):
            return httpx.Response(200, headers={"Content-Type": "text/html"}, content=b"not an image")
        return art()

    s, calls = feed(handler)
    assert not s.get(replace(GAME, backdrop=ART + "bad", picture=ART + "large"), "hero")
    assert len(calls) == 3 and not list(tmp_path.rglob("*.webp"))


def test_parallel_cover_requests_get_only_one_file(feed, tmp_path):
    s, calls = feed(lambda _: art())
    g = replace(GAME, picture=ART + "square")
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(s.get, [g] * 12))
    assert len(set(results)) == 1 and results[0]
    assert len(calls) == 1 and len(list(tmp_path.rglob("*.webp"))) == 1
    next(tmp_path.rglob("*.webp")).write_bytes(b"bad image header" * 3)
    assert s.get(g) == results[0] and len(calls) == 2


def lutris_item(**updates):
    item = dict(
        name="Cloud Trails",
        slug="cloud-trails",
        platforms=[dict(name="Windows")],
        coverart="https://lutris.net/media/igdb/cover_big/co05fg.jpg",
        banner_url="https://lutris.net/games/banner/cloud-trails.jpg",
    )
    return {**item, **updates}


def test_exact_windows_fallback_without_picking_demo_or_edition(feed):
    def handler(req):
        if req.url.host == "displaycatalog.mp.microsoft.com":
            return httpx.Response(404)
        if req.url.host == "store.steampowered.com":
            return httpx.Response(200, json={"items": []})
        if req.url.path == "/api/games":
            assert dict(req.url.params) == {"search": PC.name}
            data = [lutris_item(), lutris_item(name="Cloud Trails Demo"), lutris_item(name="Cloud Trails II")]
            return httpx.Response(200, json=dict(count=len(data), results=data))
        assert req.url.host == "lutris.net"
        return art()

    s, calls = feed(handler)
    for role, key in [("tile", "coverart"), ("hero", "banner_url"), ("poster", "coverart")]:
        assert s.get(PC, role)
        assert str(calls[-1].url) == lutris_item()[key]
    assert sum(x.url.path == "/api/games" for x in calls) == 1


@pytest.mark.parametrize(
    "page",
    [
        dict(count=1, results=[lutris_item(name="Cloud Trails Demo")]),
        dict(count=1, results=[lutris_item(platforms=[dict(name="Xbox One")])]),
        dict(count=2, results=[lutris_item(), lutris_item()]),
        dict(count=4, results=[lutris_item()], next="somewhere"),
        dict(
            count=1,
            results=[
                lutris_item(
                    coverart="https://lutris.net.invalid/a.jpg",
                    banner_url="https://lutris.net/games/banner/other.jpg",
                )
            ],
        ),
        dict(
            count=1,
            results=[
                lutris_item(
                    coverart="https://lutris.net/media/igdb/cover_big/../x.jpg",
                    banner_url="http://lutris.net/games/banner/cloud-trails.jpg",
                )
            ],
        ),
    ],
)
def test_reject_ambiguous_or_untrusted_catalog_result(feed, page):
    s, calls = feed(lambda req: httpx.Response(200, json=page))
    assert not covers.lutris_art(PC.name, s.client)
    assert len(calls) == 1


def test_no_avatar_or_list_cache_and_one_art_file_per_backup_role(feed, tmp_path):
    service, calls = feed(lambda _: art())
    for n in range(4):
        service.refresh()
        avatar = service.avatar(GAME.user, f"https://images-eds-ssl.xboxlive.com/ava?rev={n}")
        assert avatar.startswith("data:image/webp;base64,")
        assert service.get(replace(GAME, picture=ART + f"tile?id={n}"), persist=False)
    assert not list(tmp_path.rglob("*.webp"))
    for n in range(4):
        service.refresh()
        g = replace(
            GAME, picture=ART + f"tile?id={n}", backdrop=ART + f"wide?id={n}", poster=ART + f"poster?id={n}"
        )
        assert all(service.get(g, role) for role in covers.SIZES)
        assert len(list(tmp_path.rglob("*.webp"))) == 3
    total = len(calls)
    for url in [
        "file:///avatar",
        "https://attacker.invalid/image",
        "https://images.xbox.com@example.org",
        "https://shared.akamai.steamstatic.com/user",
        "",
    ]:
        assert not service.avatar("another", url)
    assert len(calls) == total
