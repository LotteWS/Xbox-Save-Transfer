from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

from .model import Fault, Game, encode, require

BROKERS = {
    "launch_xbox_app_broker.ps1": "7cfe9cbd86ddb0ac149859fab3acc086cd45243498f643169dfba4d960282137",
    "native_storage_broker.ps1": "47a56bd3e6207dc9335662ea34615f68c70c3014683af08e755d95bd494abf8c",
}


def runtime():
    folder = (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parents[1]
    )
    path = folder / "scripts"
    for name, fingerprint in BROKERS.items():
        script = path / name
        require(
            script.is_file() and hashlib.sha256(script.read_bytes()).hexdigest() == fingerprint,
            "dependency",
            "未找到原版 Xbox-Save-Transfer Windows 组件，或组件与发行版不一致。",
            name,
        )
    return path / next(iter(BROKERS))


def architecture():
    emulated = ctypes.c_ushort()
    native = ctypes.c_ushort()
    if os.name == "nt":
        try:
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.IsWow64Process2.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_ushort),
                ctypes.POINTER(ctypes.c_ushort),
            ]
            if k.IsWow64Process2(k.GetCurrentProcess(), ctypes.byref(emulated), ctypes.byref(native)):
                return {0xAA64: "ARM64", 0x8664: "x64", 0x014C: "x86"}.get(native.value, hex(native.value))
        except AttributeError:
            pass
    return os.environ.get("PROCESSOR_ARCHITEW6432", os.environ.get("PROCESSOR_ARCHITECTURE", "未知"))


def system_shell():
    base = Path(os.environ["SystemRoot"])
    for name in ("Sysnative", "System32"):
        candidate = base / name / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if candidate.is_file():
            return candidate
    raise Fault("powershell", "缺少 Windows PowerShell。", architecture())


def session_command(directory, endpoint):
    app = Path(sys.executable)
    frozen = getattr(sys, "frozen", False)
    if not frozen:
        app = app.with_name("pythonw.exe")
    require(
        app.is_file(),
        "dependency",
        "未找到原版 Xbox-Save-Transfer Windows 组件，或组件与发行版不一致。",
        app.name,
    )
    args = [str(system_shell()), "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(runtime())]
    args.extend(["-Application", str(app), "-Session", str(directory), "-PipeName", endpoint])
    if not frozen:
        args.append("-FromSource")
    return args


def run_session(args):
    if len(args) != 2 or not re.fullmatch(r"XboxSaveTransfer\.[a-f0-9]{32}", args[1]):
        return 2
    directory = Path(args[0])
    target = directory / "target.json"
    marker = directory / "profile.json"
    if (
        not directory.is_absolute()
        or not re.fullmatch(r"xbox-transfer-[a-z0-9_]{8}", directory.name)
        or not target.is_file()
        or marker.exists()
    ):
        return 2
    try:
        script = runtime().with_name("native_storage_broker.ps1")
        proc = subprocess.run(
            [
                str(system_shell()),
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
                "-Metadata",
                str(target),
                "-PipeName",
                args[1],
                "-ReadyFile",
                str(marker),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if not proc.returncode:
            return 0
        reason = f"PowerShell ({proc.returncode})"
    except (Fault, OSError) as exc:
        reason = scrub(exc)
    try:
        with marker.open("xb") as stream:
            stream.write(encode({"startupError": reason}))
    except OSError:
        pass
    return 1


def scrub(value):
    text = re.sub(
        r"(?i)\b(?:xbl3[.]0|bearer\b|authorization\b|proxy-authorization\b|set-cookie\b|cookie\b|x-xbl-lock-ext\b|signature\b|access_token\b|refresh_token\b|xsts\b)\s*[:= ]+[^\r\n]*",
        "…",
        str(value),
    )
    text = re.sub(r"(?i)https?://\S+|[a-z0-9_+/=-]{45,}|\b\d{12,}\b", "…", text)
    for k in ("USERPROFILE", "USERNAME"):
        if os.environ.get(k):
            text = re.sub(re.escape(os.environ[k]), "<用户>", text, flags=re.I)
    return text.strip()[:520]


def startup_error(text="", winerror=None):
    if winerror == 5 or re.search(r"(?i)denied|unauthorized|0x80070005|拒绝访问|权限", text):
        return Fault(
            "denied",
            "Windows 拒绝启动 Xbox 组件。请检查应用权限及组织策略。",
            f"{architecture()} · {scrub(text)}",
        )
    if winerror == 193 or "0x800700c1" in text.lower():
        return Fault(
            "architecture", "Xbox 组件无法在当前系统架构中启动。", f"{architecture()} · {scrub(text)}"
        )
    return Fault(
        "launch",
        "Xbox 组件启动失败。请检查 Windows 上的 Xbox 应用和游戏服务。",
        f"{architecture()} · {scrub(text)}",
    )


@dataclass
class Reply:
    status: int
    headers: dict
    data: bytes

    def unpack(self):
        try:
            d = json.loads(self.data.decode("utf-8-sig"))
        except (ValueError, UnicodeError) as e:
            raise Fault("reply", "Xbox 服务返回的数据无法解析。") from e
        require(isinstance(d, dict), "reply", "Xbox 服务返回的数据类型不符。")
        return d


class Pipe:
    def __init__(self, game: Game | None = None):
        require(os.name == "nt", "system", "Xbox 账号连接需要 Windows。")
        self.game = game
        self.raw = None
        self.inbox = queue.Queue()
        self.sendbox = queue.Queue()
        self.dead = False
        self.session = tempfile.TemporaryDirectory(prefix="xbox-transfer-", ignore_cleanup_errors=True)
        try:
            self._start(Path(self.session.name))
        except BaseException:
            self.close()
            raise

    def _start(self, directory):
        marker = directory / "profile.json"
        config = directory / "target.json"
        bootstrap = {"scid": str(uuid.UUID(int=0)), "xuid": "", "pfn": ""}
        config.write_bytes(encode(self.game.target() if self.game else bootstrap))
        endpoint = "XboxSaveTransfer." + uuid.uuid4().hex
        args = session_command(directory, endpoint)
        try:
            proc = subprocess.run(
                args, timeout=35, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
        except OSError as e:
            raise startup_error(str(e), getattr(e, "winerror", None)) from e
        except subprocess.TimeoutExpired as e:
            raise Fault("launch_timeout", "Xbox 组件启动超时。") from e
        if proc.returncode:
            err = proc.stderr or proc.stdout
            msg = err.decode("utf8", errors="replace")
            if "\ufffd" in msg:
                msg = err.decode("mbcs", errors="replace")
            raise startup_error(msg or f"退出码 {proc.returncode}")
        end = time.monotonic() + 72
        while time.monotonic() < end:
            try:
                profile = json.loads(marker.read_text("utf-8-sig"))
            except (OSError, ValueError):
                time.sleep(0.08)
                continue
            if "startupError" in profile:
                raise startup_error(profile["startupError"])
            if "errorType" in profile:
                hr = str(profile.get("hresult", ""))
                msg = f"{architecture()} · {profile['errorType']} · {hr} · {profile.get('errorLine', '')}"
                if hr.lower() in {"0x80070005", "0x800700c1"}:
                    raise startup_error(msg)
                raise Fault(
                    "profile", "Xbox 未能验证当前个人资料。请检查 Xbox 应用中的账号和网络。", msg, retry=True
                )
            if not profile.get("ready"):
                time.sleep(0.09)
                continue
            self.user = str(profile.get("xuid", ""))
            self.name = str(profile.get("gamertag", ""))
            self.picture = profile.get("picture") or ""
            require(
                profile.get("server_profile_verified") is True
                and self.user.isdecimal()
                and (self.game is None or self.game.user == self.user),
                "account",
                "Xbox 账号已切换，请重新读取游戏。",
            )
            try:
                self.raw = open(r"\\.\pipe" + "\\" + endpoint, "r+b", buffering=0)
            except FileNotFoundError:
                time.sleep(0.05)
                continue
            self._thread = threading.Thread(target=self._listen, daemon=True)
            self._thread.start()
            return
        raise Fault("profile_timeout", "验证 Xbox 账号超时。请检查 Xbox 游戏服务是否正常运行。")

    @classmethod
    def connect(cls, game=None):
        for lap in range(2):
            try:
                return cls(game)
            except Fault as e:
                if lap or not e.retry:
                    raise
                time.sleep(0.6)

    def _listen(self):
        import io

        try:
            with io.BufferedReader(self.raw, buffer_size=65536) as reader:
                while True:
                    packet = self.sendbox.get()
                    if packet is None:
                        self.raw.write(b'{"command":"close"}\n')
                        reader.readline()
                        return
                    if self.raw.write(packet) != len(packet):
                        return
                    line = reader.readline()
                    if not line:
                        return
                    self.inbox.put(json.loads(line))
        except (ValueError, OSError):
            pass
        finally:
            self.inbox.put(None)

    def request(self, method, url, headers, payload=b""):
        require(not self.dead, "disconnect", "Xbox 连接已经关闭。")
        try:
            msg = (
                encode(
                    dict(
                        command="http",
                        method=method,
                        url=url,
                        headers=headers,
                        body_base64=base64.b64encode(payload).decode("ascii"),
                    )
                )
                + b"\n"
            )
            self.sendbox.put(msg)
            result = self.inbox.get(timeout=75)
            if not isinstance(result, dict):
                raise OSError("disconnected")
        except (OSError, queue.Empty) as exc:
            self.dead = True
            raise Fault("disconnect", "Xbox 连接中断。如果正在上传，请先进行只读核对。") from exc
        if result.get("native_error"):
            detail = " · ".join(
                scrub(result.get(k, "")) for k in ("stage", "native_error", "hresult", "diagnostic")
            )
            raise Fault("network", "Xbox 请求未完成，请检查网络。", detail, retry=True)
        require(isinstance(result.get("status"), int), "reply", "Xbox 组件返回的状态无效。")
        try:
            fields = {k.lower(): str(v) for k, v in (result.get("headers") or {}).items()}
            raw = base64.b64decode(result.get("body_base64") or "", validate=True)
        except (ValueError, AttributeError, TypeError) as exc:
            raise Fault("reply", "Xbox 服务返回的数据无法解析。") from exc
        return Reply(result["status"], fields, raw)

    def close(self):
        if self.raw is not None:
            try:
                if not self.raw.closed:
                    self.sendbox.put(None)
                    self._thread.join(2)
                    if not self._thread.is_alive():
                        self.raw.close()
            except OSError:
                pass
        self.dead = True
        self.session.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def checked(send, ok, label, *, readonly=False, pause=time.sleep):
    for attempt in range(3):
        delay = 0.55 * (2**attempt)
        try:
            r = send()
            if r.status in ok:
                return r
            status = r.status
            reason = {
                401: "当前 Xbox 会话需要重新验证。",
                403: "当前账号无权访问这项云存档。",
                404: "未找到对应的云存档资源。",
                409: "云存档正被使用或版本已变化。",
                412: "云存档已更新，请重新读取后再操作。",
                423: "云存档当前被锁定。",
                429: "Xbox 服务请求过于频繁，稍后再试。",
            }.get(status, "Xbox 服务暂时不可用，请稍后再试。" if status >= 500 else "Xbox 服务拒绝了该请求。")
            extra = scrub(r.headers.get("x-err") or r.headers.get("x-ms-error-code") or "")
            retry_after = r.headers.get("retry-after", "")
            if retry_after.isdigit():
                delay = max(delay, float(retry_after))
            raise Fault(
                "http_" + str(status),
                reason,
                f"HTTP {status} {extra}".strip(),
                retry=status in {408, 429, 500, 502, 503, 504},
            )
        except Fault as exc:
            if not readonly or not exc.retry or attempt == 2 or delay > 8:
                raise exc.at(label) from exc
            pause(delay)


def pages(fetch):
    token = ""
    visited = set()
    for _ in range(1000):
        packet = fetch(token)
        require(
            isinstance(packet, dict) and isinstance(packet.get("pagingInfo") or {}, dict),
            "reply",
            "Xbox 服务返回的数据类型不符。",
        )
        yield packet
        token = (packet.get("pagingInfo") or {}).get("continuationToken") or packet.get("continuationToken")
        if not token:
            return
        require(isinstance(token, str) and token not in visited, "loop", "Xbox 返回了重复或无效的分页标记。")
        visited.add(token)
    raise Fault("pages", "Xbox 返回的页数超过预期，已停止读取。")


def history(pipe, diagnostics=None):
    base = f"https://titlehub.xboxlive.com/users/xuid({pipe.user})/titles/titlehistory/decoration/scid,image,detail"
    hdr = {"x-xbl-contract-version": "2", "accept-language": "zh-CN, en-US", "accept": "application/json"}

    def fetch(token):
        args = {"maxItems": "100"}
        if token:
            args["continuationToken"] = token
        return checked(
            lambda: pipe.request("GET", base + "?" + urlencode(args), hdr),
            {200},
            "读取账号的游戏历史",
            readonly=True,
        ).unpack()

    result = {}
    for page in pages(fetch):
        rows = page.get("titles")
        require(isinstance(rows, list), "titles", "服务未返回游戏历史列表。")
        for row in rows:
            if not isinstance(row, dict):
                continue
            if diagnostics:
                diagnostics(row)
            try:
                game = Game.titlehub(row, pipe.user)
            except Fault:
                continue
            result[game.key] = game
    return list(result.values())
