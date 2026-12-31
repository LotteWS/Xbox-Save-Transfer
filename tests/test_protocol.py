from __future__ import annotations

import base64
import json
from queue import Queue
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from xbox_transfer import gateway
from xbox_transfer.cloud import XboxCloud, azure_endpoint
from xbox_transfer.gateway import Pipe, Reply, checked, history, pages, startup_error
from xbox_transfer.model import Fault, Game, Part, encode

UUID_A = "6086d05e-e443-486e-8ce0-7960b093ddc9"
UUID_B = "5db4cefc-221c-4b2c-95cd-998a46293550"
SAS = "https://mockstore.blob.core.windows.net/parts/block?sig=mock%2Btest%3D&v=7"
ROW = dict(
    titleId=101,
    scid=UUID_A,
    name="River & Road",
    pfn="Demo.XboxSaveTransfer_unit",
    images=[{"type": "Poster", "url": "//images.xbox.com/p.png"}],
    detail={"availabilities": [{"ProductId": "ab12cd34ef56"}]},
    devices=["XboxSeries"],
)
GAME = Game.titlehub(ROW, "1000")
BLOB = "A + B/测试,savedGame"


def response(data=None, status=200, **headers):
    return Reply(status, headers, data if isinstance(data, bytes) else encode(data or {}))


class StubPipe:
    def __init__(self, *replies):
        self.user = GAME.user
        self.answers = list(replies)
        self.calls = []
        self.closed = False

    def request(self, verb, url, headers, body=b""):
        assert not self.closed
        self.calls.append((verb, urlsplit(url), headers.copy(), body))
        assert self.answers, "Unexpected request"
        return self.answers.pop(0)

    def close(self):
        self.closed = True


def test_history_two_pages_and_unavailable_games():
    token = "a+1&/b="
    second = {"name": "Win32 entry", "titleId": "102", "devices": ["Win32"]}
    pipe = StubPipe(
        response({"titles": [ROW, None, {}], "pagingInfo": {"continuationToken": token}}),
        response({"titles": [ROW, second]}),
    )
    assert history(pipe) == [GAME, Game.titlehub(second, "1000")]
    assert GAME.product == "AB12CD34EF56" and GAME.poster.endswith("/p.png") and GAME.ready
    assert not Game.titlehub(second, "1000").ready
    first = pipe.calls[0]
    assert first[0] == "GET" and first[1].netloc == "titlehub.xboxlive.com"
    assert first[1].path == "/users/xuid(1000)/titles/titlehistory/decoration/scid,image,detail"
    assert first[2]["x-xbl-contract-version"] == "2" and first[3] == b""
    assert parse_qs(pipe.calls[1][1].query) == {"continuationToken": [token], "maxItems": ["100"]}


def test_storage_paging_manifest_binary_and_etag():
    pipe = StubPipe(
        response({"blobs": [{"fileName": BLOB}], "continuationToken": "p/2"}),
        response({"blobs": [{"fileName": "Next,savedGame"}]}),
        response({"atoms": {"raw": UUID_B.upper() + ",binary"}}, etag='"rev2"'),
        response(b"\xff\x00\x97"),
    )
    c = XboxCloud(GAME, pipe)
    assert list(c.entries()) == [BLOB, "Next,savedGame"]
    m = c.manifest(BLOB, '"rev1"')
    assert m.etag == '"rev2"' and m.refs == {"raw": UUID_B}
    assert c.content(m.parts[0]) == b"\xff\x00\x97"
    assert parse_qs(pipe.calls[1][1].query)["continuationToken"] == ["p/2"]
    assert pipe.calls[2][1].path.endswith("/A%20%2B%20B%2F%E6%B5%8B%E8%AF%95,savedGame")
    assert pipe.calls[3][1].path.endswith("/" + UUID_B.upper() + ",binary")
    for method, u, h, body in pipe.calls:
        assert method == "GET" and body == b""
        assert u.scheme == "https" and u.netloc == "titlestorage.xboxlive.com"
        assert u.path.startswith(f"/connectedstorage/users/xuid(1000)/scids/{UUID_A}")
        assert h["x-xbl-contract-version"] == "107" and h["x-xbl-pfn"] == ROW["pfn"]
        assert "x-xbl-lock-ext" not in h
    c.close()
    assert pipe.closed


def test_size_mismatch_and_duplicate_rows():
    row = {"fileName": BLOB}
    pipe = StubPipe(response(b"a"), response({"blobs": [row, row]}))
    c = XboxCloud(GAME, pipe)
    with pytest.raises(Fault) as err:
        c.content(Part.of("data", UUID_A, 2))
    assert err.value.code == "size"
    with pytest.raises(Fault) as err:
        c.entries()
    assert err.value.code == "index"


def test_mismatched_identity_ends_before_cloud_request():
    p = StubPipe()
    p.user = "2000"
    with pytest.raises(Fault) as err:
        XboxCloud(GAME, p)
    assert err.value.code == "account" and p.closed and not p.calls


def test_write_lock_and_conditional_publish():
    pipe = StubPipe(response(status=201), response(status=204), response(status=204))
    c = XboxCloud(GAME, pipe)
    entry = {"fileName": BLOB, "displayName": "一 + 二"}
    refs = {"data": UUID_B, "untouched": UUID_A}
    with pytest.raises(Fault):
        c.publish(entry, refs, "etag")
    c.acquire()
    lock = c.lock
    with pytest.raises(Fault):
        c.acquire()
    with pytest.raises(Fault):
        c.publish(entry, refs, "")
    c.publish(entry, refs, '"etag1"')
    c.release(True)
    assert c.lock is None
    start, pub, end = pipe.calls
    assert start[0] == "PUT" and start[1].path.endswith("/lock")
    assert start[2]["x-xbl-lock-ver"] == "1"
    assert len(base64.b64decode(lock)) == 16
    assert all(call[2]["x-xbl-lock-ext"] == lock for call in pipe.calls)
    assert pub[0] == "PUT" and pub[1].path.endswith("/savedgames/A%20%2B%20B%2F%E6%B5%8B%E8%AF%95")
    assert pub[2]["if-match"] == '"etag1"' and pub[2]["content-type"] == "application/json"
    assert parse_qs(pub[1].query)["displayName"] == ["一 + 二"]
    assert parse_qs(pub[1].query)["clientFileTime"][0].endswith("Z")
    assert json.loads(pub[3]) == {"atoms": [{"name": k, "atom": v.upper()} for k, v in refs.items()]}
    assert end[0] == "DELETE" and end[1].query == "newSavesUploaded=true"


def test_rejected_lock_and_failed_release_clear_local_state():
    p = StubPipe(response(status=423), response(), response(status=503))
    c = XboxCloud(GAME, p)
    with pytest.raises(Fault) as err:
        c.acquire()
    assert err.value.code == "http_423" and c.lock is None
    c.acquire()
    with pytest.raises(Fault) as err:
        c.release(False)
    assert err.value.code == "http_503" and c.lock is None
    assert len(p.calls) == 3 and p.calls[-1][1].query == "newSavesUploaded=false"


def install_storage(monkeypatch, handler):
    original = httpx.Client

    def fake(**kw):
        assert not kw["follow_redirects"] and not kw["trust_env"]
        return original(transport=httpx.MockTransport(handler), **kw)

    monkeypatch.setattr(httpx, "Client", fake)


@pytest.mark.parametrize("size", [0, 13, 4 * 1024 * 1024, 4 * 1024 * 1024 + 3])
def test_block_upload(monkeypatch, tmp_path, size):
    data = tmp_path / "piece"
    data.write_bytes(b"z" * size)
    pipe = StubPipe(response(), response({"blobUri": SAS}), response(status=204), response(status=204))
    c = XboxCloud(GAME, pipe)
    blocks = []

    def handler(req):
        assert req.method == "PUT"
        assert str(req.url).startswith(SAS + "&comp=block&blockid=")
        assert not {"authorization", "cookie", "x-xbl-lock-ext", "x-xbl-pfn"} & set(req.headers)
        assert req.headers["x-ms-blob-type"] == "BlockBlob"
        assert req.headers["Content-Type"] == "application/octet-stream"
        block = req.url.params["blockid"]
        assert base64.b64decode(block) == len(blocks).to_bytes(4, "little")
        blocks.append((block, req.content))
        return httpx.Response(201)

    install_storage(monkeypatch, handler)
    progress = []
    c.acquire()
    c.upload(UUID_A, data, lambda *args: progress.append(args))
    c.release(False)
    assert [len(v) for _, v in blocks] == [min(size - i, 4194304) for i in range(0, size, 4194304)]
    assert b"".join(v for _, v in blocks) == data.read_bytes()
    assert progress == [(min(i + 4194304, size), size) for i in range(0, size, 4194304)]
    assert len(pipe.calls) == 4
    begin, done = pipe.calls[1:3]
    assert begin[0] == done[0] == "POST"
    assert begin[1].path == done[1].path and begin[1].path.endswith("/atoms/" + UUID_A.upper())
    assert not begin[1].query and done[1].query == "commit=true"
    assert json.loads(begin[3]) == {"size": size}
    assert json.loads(done[3]) == {"size": size, "blockIds": [k for k, _ in blocks]}


@pytest.mark.parametrize("status", [307, 401, 503, None])
def test_failed_block_never_committed_or_replayed(monkeypatch, tmp_path, status):
    file = tmp_path / "source"
    file.write_bytes(b"raw")
    pipe = StubPipe(response(), response({"BlobUri": SAS}), response(status=204))
    c = XboxCloud(GAME, pipe)
    hits = []

    def fail(req):
        hits.append(req.method)
        if status is None:
            raise httpx.WriteTimeout("synthetic token mock123")
        return httpx.Response(status, headers={"Location": "https://invalid.local"})

    install_storage(monkeypatch, fail)
    c.acquire()
    with pytest.raises(Fault) as err:
        c.upload(UUID_A, file, lambda *_: pytest.fail("Rejected data counted as progress"))
    assert err.value.code == "block" and "mock" not in err.value.detail
    c.release(False)
    assert hits == ["PUT"] and [x[0] for x in pipe.calls] == ["PUT", "POST", "DELETE"]


@pytest.mark.parametrize(
    "address",
    [
        "http://mock.blob.core.windows.net/a",
        "https://mock.blob.core.windows.net.evil.invalid/a",
        "https://mock.blob.core.windows.net@evil.invalid/a",
        "https://other@mock.blob.core.windows.net/a",
        "https://mock.blob.core.windows.net/",
        "https://mock.blob.core.windows.net/a#fragment",
        "https://mock.blob.core.windows.net:123/a",
        r"https://mock.blob.core.windows.net/a\b",
        "https://127.0.0.1/a",
        "file:///C:/test",
        "https://mock.blob.core.windows.net/a b",
    ],
)
def test_signed_endpoint_rejects_unexpected_hosts(address):
    with pytest.raises(Fault) as err:
        azure_endpoint(address)
    assert err.value.code == "blob_host"


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 504])
def test_bounded_retry_only_for_reads(status):
    attempts = []
    pauses = []

    def fail():
        attempts.append(status)
        return response(status=status)

    with pytest.raises(Fault) as err:
        checked(fail, {200}, "Read", readonly=True, pause=pauses.append)
    assert pauses == [0.55, 1.1] and len(attempts) == 3
    assert f"HTTP {status}" in err.value.detail and "Read" in err.value.detail
    attempts.clear()
    with pytest.raises(Fault):
        checked(fail, {200}, "Send", pause=pytest.fail)
    assert attempts == [status]


@pytest.mark.parametrize("status", [401, 403, 404, 409, 412, 423, 429])
def test_nontransient_or_long_retry_after_stops(status):
    with pytest.raises(Fault) as err:
        checked(
            lambda: response(status=status, **{"retry-after": "60"}),
            {200},
            "Read",
            readonly=True,
            pause=pytest.fail,
        )
    assert err.value.code == f"http_{status}"


def test_transient_read_retry_and_then_success():
    responses = iter(
        [
            Fault("network", "offline", retry=True),
            response(status=429, **{"retry-after": "2"}),
            response(b"ok"),
        ]
    )

    def send():
        result = next(responses)
        if isinstance(result, Exception):
            raise result
        return result

    delays = []
    assert checked(send, {200}, "Read", readonly=True, pause=delays.append).data == b"ok"
    assert delays == [0.55, 2]


@pytest.mark.parametrize(
    ("msg", "code", "expected"),
    [
        ("", 5, "denied"),
        ("hr=0x80070005", None, "denied"),
        ("拒绝访问", None, "denied"),
        ("", 193, "architecture"),
        ("hr=0x800700C1", None, "architecture"),
        ("generic", None, "launch"),
    ],
)
def test_diagnostic_classification(monkeypatch, msg, code, expected):
    monkeypatch.setattr(gateway, "architecture", lambda: "ARM64")
    f = startup_error(msg, code)
    assert f.code == expected and "ARM64" in f.detail


def test_system_shell_prefers_native_view(monkeypatch, tmp_path):
    monkeypatch.setenv("SystemRoot", str(tmp_path))
    with pytest.raises(Fault):
        gateway.system_shell()
    for feature in ["System32", "Sysnative"]:
        exe = tmp_path / feature / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        exe.parent.mkdir(parents=True)
        exe.touch()
        assert gateway.system_shell() == exe


def test_fresh_profile_retries_once_only(monkeypatch):
    pauses = []
    monkeypatch.setattr(gateway.time, "sleep", pauses.append)
    attempts = []

    def failed(self, game):
        attempts.append(game)
        raise Fault("profile", "no profile", retry=True)

    monkeypatch.setattr(Pipe, "__init__", failed)
    with pytest.raises(Fault) as err:
        Pipe.connect(GAME)
    assert err.value.code == "profile" and attempts == [GAME, GAME] and pauses == [0.6]


def test_pipe_envelope_and_lost_connection():
    p = Pipe.__new__(Pipe)
    p.dead = False
    p.inbox = Queue()
    p.sendbox = Queue()
    p.inbox.put(dict(status=200, headers={"ETag": "tag"}, body_base64="YWI="))
    result = p.request("POST", "https://example.invalid", {}, b"x")
    assert result == Reply(200, {"etag": "tag"}, b"ab")
    assert json.loads(p.sendbox.get_nowait())["body_base64"] == "eA=="
    p.inbox.put(None)
    with pytest.raises(Fault) as err:
        p.request("GET", "", {})
    assert err.value.code == "disconnect" and p.dead


@pytest.mark.parametrize("value", [b"[]", b"", b"{", b"\xff"])
def test_malformed_json(value):
    with pytest.raises(Fault) as err:
        response(value).unpack()
    assert err.value.code == "reply"


@pytest.mark.parametrize("token", ["cycle", 23, ["wrong"]])
def test_stuck_pages_stop(token):
    with pytest.raises(Fault) as err:
        list(pages(lambda _: {"pagingInfo": {"continuationToken": token}}))
    assert err.value.code == "loop"


def test_title_storage_data_not_found_is_only_a_display_state():
    missing = response({"code": 2005, "source": "TitleStorage"}, status=404)
    cloud = XboxCloud(GAME, StubPipe(missing, missing, response({"blobs": []})))
    assert cloud.entries(display=True) == {} and cloud.storage_absent
    with pytest.raises(Fault) as strict:
        cloud.entries()
    assert strict.value.code == "http_404"
    assert cloud.entries(display=True) == {} and not cloud.storage_absent
    cloud = XboxCloud(GAME, StubPipe(response({"blobs": [], "continuationToken": "next"}), missing))
    with pytest.raises(Fault) as later:
        cloud.entries(display=True)
    assert later.value.code == "http_404"


@pytest.mark.parametrize("data", [b"", {}, {"code": 2005}, {"code": 2006, "source": "TitleStorage"}])
def test_unconfirmed_not_found_is_an_error(data):
    cloud = XboxCloud(GAME, StubPipe(response(data, status=404)))
    with pytest.raises(Fault) as failure:
        cloud.entries(display=True)
    assert failure.value.code == "http_404"


@pytest.mark.parametrize("frozen", [True, False])
def test_broker_uses_a_windowed_entry_and_console_free_child(tmp_path, monkeypatch, frozen):
    exe = tmp_path / ("Xbox-Save-Transfer.exe" if frozen else "python.exe")
    host = exe if frozen else tmp_path / "pythonw.exe"
    host.touch()
    session = tmp_path / "a b" / "xbox-transfer-a01foo__"
    session.mkdir(parents=True)
    (session / "target.json").write_bytes(b"{}")
    name = "XboxSaveTransfer." + "a" * 32
    monkeypatch.setattr(gateway.sys, "frozen", frozen, raising=False)
    monkeypatch.setattr(gateway.sys, "executable", str(exe))
    monkeypatch.setattr(gateway, "system_shell", lambda: tmp_path / "powershell.exe")
    monkeypatch.setattr(gateway, "runtime", lambda: tmp_path / "launch_xbox_app_broker.ps1")
    monkeypatch.setattr(gateway.subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)
    commands = []

    def run(argv, **kwargs):
        commands.append((argv, kwargs))
        return gateway.subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(gateway.subprocess, "run", run)
    args = gateway.session_command(session, name)
    assert args[args.index("-Application") + 1] == str(host)
    assert ("-FromSource" in args) != frozen
    assert gateway.run_session([str(session), "other"]) == 2
    assert gateway.run_session([str(session), name]) == 0
    assert len(commands) == 1
    argv, opts = commands[0]
    assert opts["creationflags"] == 0x08000000
    assert argv[argv.index("-File") + 1] == str(tmp_path / "native_storage_broker.ps1")
    assert argv[argv.index("-Metadata") + 1] == str(session / "target.json")
    assert argv[argv.index("-PipeName") + 1] == name
