from __future__ import annotations

import ctypes
import json
import os
import shutil
import string
import threading
import time
from contextlib import suppress
from pathlib import Path

from . import __version__, experiments, updates
from . import workspace as ws
from .covers import Covers
from .gateway import architecture, scrub
from .model import Fault, require
from .notices import OPERATIONS, notify
from .placement import Display, enable_monitor_dpi, initial_monitor, monitor_info
from .presentation import Text
from .service import Service

RESOURCES = Path(__file__).resolve().parents[1] / "ui"


def document():
    layout = (RESOURCES / "index.html").read_text("utf8")
    for key, file in (("STYLE", "theme.css"), ("MARK", "mark.svg"), ("SCRIPT", "app.js")):
        parts = [RESOURCES / file]
        if key in ("SCRIPT", "STYLE"):
            parts += sorted(RESOURCES.glob("part*" + Path(file).suffix))
        layout = layout.replace("{{" + key + "}}", "\n".join(f.read_text("utf8") for f in parts))
    return layout


def drives():
    out = []
    if os.name == "nt":
        for c in string.ascii_uppercase:
            d = c + ":\\"
            if ctypes.windll.kernel32.GetDriveTypeW(d) not in (2, 3):
                continue
            with suppress(OSError):
                out.append(dict(root=d, free=shutil.disk_usage(d).free))
    return out


class Desktop:
    _service = Service

    def __init__(self, base, mode):
        self._release = None
        self._checked = False
        self._stage = ""
        self._busy = threading.Lock()
        self._counts = threading.BoundedSemaphore(2)
        self._closing = False
        self._view = None
        self._state = self._service(base, mode, report=self._progress)
        self._covers = Covers(self._state.data / "art")
        self._avatar = ""
        self._max = False
        self._active = ""
        self._started = 0
        self._allow_close = False
        self._placement = None
        self._saved = self._state.lib.get("window:placement") or {}
        if not isinstance(self._saved, dict):
            self._saved = {}
        self._close_dispatch = threading.Lock()

    def check_update(self):
        if not self._checked:
            self._checked = True
            self._release = updates.latest()
        return self._release.public() if self._release else None

    def _progress(self, text):
        self._stage = str(text)

    def progress(self):
        return dict(
            stage=Text(self._state.languages).render(self._stage),
            action=self._active,
            busy=self._busy.locked(),
            seconds=int(time.monotonic() - self._started) if self._started else 0,
        )

    def cover(self, key, role):
        game = self._state.games.get(key)
        if not game or game.env != "xbox":
            return ""
        try:
            enumerated = self._state.meta.get(key, {}).get("source") == "history"
            backed = bool(self._state.lib.execute("SELECT 1 FROM batches WHERE game=? LIMIT 1", (key,)))
            return self._covers.get(game, role, enumerated=enumerated, persist=backed)
        except Exception:
            return ""

    def catalog(self, key, request):
        with self._counts:
            if self._closing:
                return None
            try:
                return self._state.count_game(key, request)
            except Exception:
                if self._closing:
                    return None
                return {"cloudCount": None, "cloudError": "catalog"}

    def frame(self, op):
        w = self._view
        if w is None:
            return
        if op == "minimize":
            w.minimize()
        elif op == "maximize":
            if self._max:
                w.restore()
            else:
                w.maximize()
        elif op == "close":
            if self._busy.locked():
                return "busy"
            self._allow_close = True
            w.destroy()
        elif op == "move":
            import win32api
            import win32con
            import win32gui

            x, y = win32gui.GetCursorPos()
            hwnd = w.native.Handle.ToInt64()
            if not win32api.GetAsyncKeyState(win32con.VK_LBUTTON) & 0x8000:
                return self._max
            if self._max:
                left, top, right, _ = win32gui.GetWindowRect(hwnd)
                offset = (x - left) / max(1, right - left)
                w.restore()
                restored_left, _, restored_right, _ = win32gui.GetWindowRect(hwnd)
                win32gui.SetWindowPos(
                    hwnd,
                    0,
                    round(x - offset * (restored_right - restored_left)),
                    top,
                    0,
                    0,
                    win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE,
                )
            win32gui.PostMessage(
                hwnd, win32con.WM_NCLBUTTONDOWN, win32con.HTCAPTION, (x & 65535) | ((y & 65535) << 16)
            )
        elif (
            op in ("left", "right", "top", "bottom", "topleft", "topright", "bottomleft", "bottomright")
            and not self._max
        ):
            self._resize_edge(op)
        return self._max

    def _resize_edge(self, edge):
        import win32api
        import win32con
        import win32gui

        form = self._view.native
        hwnd = form.Handle.ToInt64()
        x0, y0 = win32gui.GetCursorPos()
        x, y, r, b = win32gui.GetWindowRect(hwnd)
        min_w, min_h = form.MinimumSize.Width, form.MinimumSize.Height
        prior = (x0, y0)
        while not self._closing and win32api.GetAsyncKeyState(win32con.VK_LBUTTON) & 0x8000:
            pos = win32gui.GetCursorPos()
            if pos != prior:
                dx, dy = pos[0] - x0, pos[1] - y0
                left = min(x + dx, r - min_w) if "left" in edge else x
                top = min(y + dy, b - min_h) if "top" in edge else y
                right = max(r + dx, x + min_w) if "right" in edge else r
                bottom = max(b + dy, y + min_h) if "bottom" in edge else b
                win32gui.SetWindowPos(
                    hwnd,
                    0,
                    left,
                    top,
                    right - left,
                    bottom - top,
                    win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE,
                )
                prior = pos
            time.sleep(0.012)

    def _pick(self, kind, filename="", formats=()):
        import webview

        choice = {
            "folder": webview.FileDialog.FOLDER,
            "file": webview.FileDialog.OPEN,
            "save": webview.FileDialog.SAVE,
        }[kind]
        initial = Path.home() / "Downloads"
        formats = tuple(Text(self._state.languages).get(f) for f in formats)
        selection = self._view.create_file_dialog(
            choice,
            directory=str(initial if initial.is_dir() else Path.home()),
            allow_multiple=False,
            file_types=formats,
            save_filename=filename,
        )
        if not selection:
            return None
        return Path(selection if isinstance(selection, str) else selection[0])

    def _folder(self, kind, uid):
        s = self._state
        if kind == "root":
            p = s.root
            p.mkdir(parents=True, exist_ok=True)
        elif kind == "game":
            p = s.base
            p.mkdir(parents=True, exist_ok=True)
        else:
            p = s.pick_batch(uid) if uid else s.active()
            if kind == "editable":
                p = p / "slots"
        require(p.is_dir(), "directory", "目录不存在，可能已被移动。")
        os.startfile(str(p))

    def _handle(self, op, d):
        s = self._state
        if op == "state":
            return None
        if op == "clientError":
            raise Fault(
                "interface", "界面操作未完成。", scrub(d.get("kind", "")) + " · " + scrub(d.get("where", ""))
            )
        if op == "retryArt":
            self._covers.products.clear()
            self._covers.unavailable.clear()
            return True
        if op == "seen":
            s.lib.acknowledge(s.env, s.user, d.get("seq"))
            return True
        if op == "seenQueue":
            s.lib.acknowledge_many(s.env, s.user, d["seqs"])
            return True
        if op == "copyNotice":
            item = next((x for x in s.lib.inbox(s.env, s.user) if x["seq"] == d["seq"]), None)
            require(item, "notice", "该通知不存在。")
            import win32clipboard

            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(
                    Text(s.languages).render(item["diagnostics"]), win32clipboard.CF_UNICODETEXT
                )
            finally:
                win32clipboard.CloseClipboard()
            return True
        if op in ("connect", "profile"):
            self._avatar = ""
            if op == "connect":
                s.connect()
                self._covers.refresh()
            else:
                s.identify()
            if s.env == "xbox" and s.verified:
                with suppress(Exception):
                    self._avatar = self._covers.avatar(s.user, s.picture)
            return
        if op == "countReport":
            if not s.count_request or s.count_request != d.get("request") or not s.verified:
                return None
            return [
                g.name + " · " + str(error)[:60]
                for key, error in d.get("errors", {}).items()
                if (g := s.games.get(key))
            ]
        if op == "artMiss":
            return [
                g.name + " · " + g.title + " · " + reason
                for key in d.get("keys", [])
                if (g := s.games.get(key))
                for reason in [self._covers.failures.get(key, "未取得可用图像")]
            ]
        if op == "select":
            return s.open_game(d["key"])
        if op == "tag":
            return s.favorite(d["key"], d["flag"], d["value"])
        if op == "preferences":
            return s.set_pref(d["name"], d["value"])
        if op in ("updateVisit", "updateDownload"):
            release = self._release
            require(release and d.get("tag") == release.tag, "release", "请重新检查更新。")
            if op == "updateVisit":
                os.startfile(release.page)
                return True
            path = self._pick("save", release.name)
            if not path:
                return False
            s.check_export_path(path)
            return updates.download(release, path, self._progress)
        if op == "labToggle":
            return experiments.toggle(s, d.get("id"), d.get("enabled"), d.get("phrase"))
        if op == "labList":
            return experiments.begin(s)
        if op == "labPick":
            return experiments.pick(s, d, self._pick)
        if op == "labDirectory":
            return experiments.directory(s, d)
        if op == "labPreview":
            return experiments.preview(s, d)
        if op == "labDo":
            return experiments.execute(s, d)
        if op == "languageTemplate":
            return str(s.languages.template())
        if op == "languageDirectory":
            os.startfile(str(s.languages.directory))
            return True
        if op == "root":
            folder = self._pick("folder")
            if folder:
                s.set_root(folder)
            return bool(folder)
        if op == "drive":
            require(d["drive"] in [r["root"] for r in drives()], "drive", "请选择本地磁盘。")
            s.set_root(Path(d["drive"]) / "Xbox-Save-Transfer")
            return True
        if op == "metadata":
            path = self._pick("file", formats=("游戏元数据 (*.json)",))
            if path:
                s.add_metadata(path)
            return bool(path)
        if op == "open":
            return self._folder(d["kind"], d.get("uid"))
        if op == "chooseSource":
            kind = d["kind"]
            if kind == "batch":
                require(
                    d.get("game") == s.selected and s.selected, "selection", "当前游戏已经切换，请重新打开。"
                )
                require(d.get("batch") == s.session.active(), "batch", "当前批次已经切换。")
                root = s.active()
                return s.sources.downloaded(root, ws.load(root, s.game, full=True))
            path = self._pick(
                "folder" if kind == "folder" else "file", formats=("ZIP (*.zip)",) if kind == "zip" else ()
            )
            if path:
                if kind == "file" and path.suffix.casefold() == ".zip":
                    kind = "zip"
                return s.sources.choose(path, kind)
            return False
        if op == "localRead":
            return s.sources.item(d["source"]).document()
        if op == "localSave":
            src = s.sources.item(d["source"])
            name = Path(src.public()["name"])
            path = self._pick("save", name.stem + "-edit" + name.suffix)
            if path:
                s.save_local(d["source"], d["document"], path)
            return bool(path)
        if op == "preparePlace":
            return s.prepare_place(d["container"], d["name"], d["source"])
        if op == "place":
            return s.place(d["token"], d.get("confirmed"))
        if op == "cancelPlace":
            s.sources.change = None
            return True
        if op == "editDirectory":
            folder = s.active()
            slot = ws.load(folder, s.game)["slots"].get(d["container"])
            require(slot, "slot", "此存档不在本次下载中。")
            os.startfile(str(ws.location(folder, slot, 0, True).parent))
            return True
        if op == "scan":
            return s.scan()
        if op == "download":
            return s.download(d["token"], d["names"])
        if op == "view":
            return s.view(d.get("uid", ""))
        if op == "backup":
            return s.backup().name
        if op == "export":
            to = self._pick("save", s.active().name + ".zip", ("存档备份 (*.zip)",))
            if to:
                s.export(to)
            return bool(to)
        if op in ("import", "importFolder"):
            path = (
                self._pick("folder")
                if op == "importFolder"
                else self._pick("file", formats=("Xbox Save Transfer 备份 (*.zip)",))
            )
            if path:
                s.import_archive(path)
            return bool(path)
        if op == "replace":
            src = self._pick("file")
            if src:
                s.replace_file(d["container"], d["name"], src)
            return bool(src)
        if op == "reset":
            s.replace_file(d["container"], d["name"], None)
            return True
        if op == "read":
            return s.read_file(d["container"], d["name"])
        if op == "edit":
            s.save_file(d["container"], d["name"], d["document"])
            return True
        if op == "preview":
            return s.preview(d.get("names", []), d.get("mode", "upload"), d.get("backup", ""))
        if op == "restoreTargets":
            return list(ws.load(s.pick_batch(d["uid"]), s.game, full=True)["slots"])
        if op == "discard":
            return s.cancel_preview()
        if op == "send":
            return s.send(d["token"], d.get("confirmed"))
        if op == "check":
            return s.verify_last()
        if op == "drives":
            return drives()
        raise Fault("unknown", "请求的操作不可用。")

    def run(self, op, d=None):
        if self._closing or not self._busy.acquire(blocking=False):
            return dict(ok=False, error=dict(code="busy", message="请等待当前操作完成。"))
        self._active = op
        self._stage = ""
        self._started = time.monotonic()
        result = {}
        try:
            data = d if isinstance(d, dict) else {}
            if op in {
                "view",
                "labList",
                "labPick",
                "labDo",
                "labDirectory",
                "labPreview",
                "download",
                "scan",
                "replace",
                "edit",
                "reset",
                "send",
                "preview",
                "backup",
                "import",
                "importFolder",
                "export",
                "check",
                "place",
                "preparePlace",
                "restoreTargets",
                "read",
                "editDirectory",
            }:
                require(
                    data.get("game") == self._state.selected and self._state.selected,
                    "selection",
                    "当前游戏已经切换，请重新打开。",
                )
            if op in {
                "replace",
                "edit",
                "reset",
                "send",
                "preview",
                "backup",
                "export",
                "read",
                "editDirectory",
                "place",
                "preparePlace",
                "restoreTargets",
            }:
                require(data.get("batch") == self._state.session.active(), "batch", "当前批次已经切换。")
            result = {"ok": True, "value": self._handle(op, data)}
        except Exception as exc:
            if isinstance(exc, Fault):
                error = exc.public()
            elif isinstance(exc, OSError):
                error = dict(
                    code="io",
                    message="文件操作未能完成，请检查磁盘空间、路径及权限。",
                    detail=scrub(str(exc)),
                )
            else:
                error = dict(
                    code="unexpected",
                    message="无法完成此操作。",
                    detail=type(exc).__name__ + " · " + scrub(exc),
                )
            result = {"ok": False, "error": error}
            if (
                op in {"scan", "connect", "profile", "download", "send", "check", "labDo", "labList"}
                and self._state.env == "xbox"
                and error["code"] in {"account", "profile", "profile_timeout", "http_401"}
            ):
                self._state.verified = False
                self._state.cancel_preview()
            if op in {"scan", "connect", "download", "backup", "check"} and self._state.selected:
                with suppress(Exception):
                    self._state.lib.event(self._state.game, op, "未完成", detail=error["message"])
        finally:
            try:
                if not result.get("ok") or op in OPERATIONS:
                    result["notice"] = notify(self._state, op, data, result, self._stage, self._started)
                if not result.get("ok") or op not in ("drives", "read", "localRead"):
                    result["state"] = self._state.public(
                        reuse=op
                        in {
                            "seen",
                            "seenQueue",
                            "copyNotice",
                            "tag",
                            "preferences",
                            "languageTemplate",
                            "languageDirectory",
                            "artMiss",
                            "retryArt",
                            "open",
                            "editDirectory",
                            "clientError",
                        }
                    )
                    result["state"]["avatar"] = self._avatar if self._state.verified else ""
                    result["state"]["maximized"] = self._max
                    result["state"].update(version=__version__, architecture=architecture())
                    if op == "state" or (op == "preferences" and data.get("name") == "language"):
                        result["strings"] = self._state.languages.current["strings"]
                Text(self._state.languages).present(result, self._state, op)
            except Exception as problem:
                if result.get("ok"):
                    result["displayFault"] = dict(
                        code="display",
                        message="操作已返回，但无法刷新本地状态。请勿重复提交。",
                        detail=type(problem).__name__,
                    )
                    if op == "state":
                        result["displayFault"]["message"] = "无法加载本地状态。"
                else:
                    result["error"]["detail"] = (
                        result["error"].get("detail", "") + " · " + type(problem).__name__
                    )
                with suppress(Exception):
                    fault = result.get("displayFault") or result["error"]
                    self._state.lib.notify(
                        self._state.env,
                        self._state.user,
                        self._state.selected,
                        op,
                        "warning",
                        fault["message"],
                        fault["detail"],
                        scrub(fault["detail"]),
                    )
            finally:
                self._active = ""
                self._busy.release()
        return result

    def _close(self):
        self._closing = True
        self._state.count_request = ""
        if self._placement:
            with suppress(Exception):
                self._state.lib.put("window:placement", self._placement)
        self._state.close()
        self._covers.close()

    def _bind(self, window, display, maximize):
        self._view = window

        def configure():
            import win32api
            import win32con
            from System.Drawing import Rectangle, Size
            from System.Reflection import BindingFlags
            from System.Windows.Forms import AutoScaleMode, FormStartPosition, FormWindowState, Screen

            form = window.native
            form.WindowState = FormWindowState.Normal
            form.AutoScaleMode = getattr(AutoScaleMode, "None")
            form.StartPosition = FormStartPosition.Manual
            form.MinimumSize = Size(*display.minimum)
            form.Bounds = Rectangle(*display.restore(self._saved))
            prop = form.GetType().GetProperty(
                "MaximizedBounds", BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public
            )
            hwnd = form.Handle.ToInt64()
            last = [None]

            def set_bounds(*args):
                if int(form.WindowState) == 1:
                    return
                screen = Screen.FromControl(form)
                area = screen.WorkingArea
                dpi = ctypes.windll.user32.GetDpiForWindow(hwnd)
                token = (screen.DeviceName, dpi, area.X, area.Y, area.Width, area.Height)
                if last[0] == token:
                    return
                last[0] = token
                current = Display(screen.DeviceName, (area.X, area.Y, area.Right, area.Bottom), dpi / 96 or 1)
                form.MinimumSize = Size(*current.minimum)
                limit = Rectangle(area.X - screen.Bounds.X, area.Y - screen.Bounds.Y, area.Width, area.Height)
                if prop and prop.GetValue(form, None) != limit:
                    prop.SetValue(form, limit, None)

            def remember(sender, event):
                if event.Cancel:
                    return
                state = int(form.WindowState)
                rect = form.Bounds if state == 0 else form.RestoreBounds
                if rect.Width <= 0 or rect.Height <= 0:
                    return
                center = (rect.X + rect.Width // 2, rect.Y + rect.Height // 2)
                target = monitor_info(win32api.MonitorFromPoint(center, win32con.MONITOR_DEFAULTTONEAREST))
                self._placement = target.remember(
                    (rect.X, rect.Y, rect.Width, rect.Height), state == 2 or (state == 1 and self._max)
                )

            set_bounds()
            form.LocationChanged += set_bounds
            form.FormClosing += remember
            if hasattr(form, "DpiChanged"):
                form.DpiChanged += set_bounds
            if maximize:
                form.Opacity = 0

                def shown(sender, event):
                    try:
                        form.Bounds = Rectangle(*display.restore(self._saved))
                        set_bounds()
                        form.WindowState = FormWindowState.Maximized
                        self._max = True
                    finally:
                        form.Opacity = 1

                form.Shown += shown

        def closing():
            if self._allow_close:
                return not self._busy.locked()
            if not window.events.loaded.is_set():
                return not self._busy.locked()

            def request():
                try:
                    window.run_js("window.requestClose?.()")
                finally:
                    self._close_dispatch.release()

            if self._close_dispatch.acquire(blocking=False):
                threading.Thread(target=request, daemon=True).start()
            return False

        def resized(*args):
            try:
                was = self._max
                state = int(window.native.WindowState)
                if state == 1:
                    return
                self._max = state == 2
                if was == self._max or not window.events.loaded.is_set():
                    return
                window.run_js("window.syncFrame?.(" + json.dumps(self._max) + ")")
            except Exception:
                pass

        window.events.before_show += configure
        window.events.closing += closing
        window.events.resized += resized
        window.events.maximized += resized
        window.events.restored += resized


def main():
    import argparse

    enable_monitor_dpi()
    import webview

    p = argparse.ArgumentParser(prog="Xbox-Save-Transfer", description=f"Xbox Save Transfer · {__version__}")
    p.add_argument("--maximized", action="store_true")
    default_data = (
        os.environ.get("XST_DATA_DIR")
        or Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Xbox-Save-Transfer"
    )
    p.add_argument("--data-dir", "--data", dest="data", type=Path, default=Path(default_data))
    args = p.parse_args()
    app = Desktop(args.data, "xbox")
    title = "Xbox Save Transfer · " + __version__
    display = initial_monitor(app._saved)
    _, _, width, height = display.restore(app._saved)
    window = webview.create_window(
        title,
        html=document(),
        js_api=app,
        width=round(width / display.scale),
        height=round(height / display.scale),
        min_size=tuple(round(v / display.scale) for v in display.minimum),
        resizable=True,
        frameless=True,
        easy_drag=False,
        shadow=True,
        background_color="#060709",
        zoomable=False,
        text_select=False,
    )
    app._bind(window, display, args.maximized or app._saved.get("maximized") is True)
    try:
        webview.start(gui="edgechromium", debug=False, private_mode=True, icon=str(RESOURCES / "app.ico"))
    finally:
        app._close()
