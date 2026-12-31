from __future__ import annotations

import hashlib
import io
import os
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import sync_playwright

from tests.storage import SimCloud
from xbox_transfer.desktop import document

pytestmark = pytest.mark.ui
FIRST = "Slot01,savedGame"
SECOND = "Slot02,savedGame"
THIRD = "Slot03,savedGame"


@pytest.fixture(scope="module")
def edge():
    roots = [os.getenv("ProgramFiles(x86)"), os.getenv("ProgramFiles"), os.getenv("LOCALAPPDATA")]
    installs = [Path(root) / "Microsoft/Edge/Application/msedge.exe" for root in roots if root]
    exe = next((p for p in installs if p.is_file()), None)
    if not exe:
        pytest.skip("Install Edge to run native desktop UI tests")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=str(exe),
            headless=True,
            args=["--disable-background-networking", "--disable-sync", "--no-first-run"],
        )
        try:
            yield browser
        finally:
            browser.close()


class Screen:
    def __init__(self, page, app):
        self.page = page
        self.app = app
        self.s = app._state
        self.log = []
        self.frames = []
        self.failures = []
        self.dialogs = []
        self.s.backend = self.backend
        app._pick = self.pick
        app.frame = lambda op: self.frames.append(op)
        page.on("pageerror", lambda err: self.failures.append(str(err)))
        page.set_default_timeout(6500)
        page.route("**/*", lambda route: route.abort())
        for f in ("run", "cover", "progress", "frame", "catalog"):
            page.expose_function("desktop" + f, getattr(app, f))
        page.evaluate(
            "window.pywebview={api:{run:desktoprun,cover:desktopcover,progress:desktopprogress,frame:desktopframe,catalog:desktopcatalog}}"
        )
        page.set_content(document())
        page.evaluate("window.dispatchEvent(new Event('pywebviewready'))")
        page.wait_for_selector("#main .resumeCard")
        self.wait()

    def backend(self, game):
        assert game.env == "demo"
        instance = SimCloud(game, self.s.data / "simulation")
        instance.log = self.log
        return instance

    def pick(self, kind, *args, **kwargs):
        assert self.dialogs, "Unexpected system file dialog"
        expected, path = self.dialogs.pop(0)
        assert kind == expected
        return path

    def wait(self, expected=""):
        self.page.evaluate(
            """async id=>{
            for(let i=0;i<300;i++){
                if(!working&&(!id||id===dialogState))return;
                await new Promise(r=>setTimeout(r,25))
            }
            throw new Error('Expected '+id+' current dialog '+dialogState+' working '+working)
        }""",
            expected,
        )

    def tap(self, selector, expected=""):
        self.page.locator(selector).first.click()
        self.wait(expected)

    def modal(self, name, expected=""):
        self.tap(f"#modal button[data-act={name}]", expected)

    def settle(self, selector):
        self.page.locator(selector).first.evaluate("""async node=>{
            await new Promise(requestAnimationFrame);
            const animations=node.getAnimations({subtree:true});
            for(let p=node.parentElement;p;p=p.parentElement)animations.push(...p.getAnimations());
            await Promise.allSettled(animations.filter(a=>Number.isFinite(a.effect.getTiming().iterations)).map(a=>a.finished))
        }""")

    def rect(self, selector):
        return [round(v) for v in self.page.locator(selector).first.bounding_box().values()]

    def detail(self):
        if not self.page.locator("#main .gameCard").count():
            self.tap("#nav [data-page=library]")
        self.tap("#main .gameCard")

    def open(self):
        self.detail()
        self.tap(".mainActions [data-act=picker]", "picker")
        assert self.page.locator("#pickRows input").count() == 10

    def slot(self, number):
        return self.page.locator(f'#pickRows input[value="Slot{number:02},savedGame"]')

    def download(self, *numbers):
        for i in numbers:
            self.slot(i).check()
        self.modal("download", "batch")

    def edit(self):
        self.tap(f'#batchRows button[data-id="{SECOND}"]', "files")
        self.modal("read", "edit")
        body = self.page.input_value("#editor")
        assert "1220" in body
        self.page.fill("#editor", body.replace("1220", "6777"))

    def payloads(self):
        c = SimCloud(self.s.game, self.s.data / "simulation")
        try:
            return {
                name: {p.name: hashlib.sha256(c.content(p)).digest() for p in c.manifest(name).parts}
                for name in c.entries()
            }
        finally:
            c.close()

    def events(self, name):
        return [k for op, k in self.log if name == op]


@pytest.fixture
def ui(edge, app):
    context = edge.new_context(
        viewport={"width": 1920, "height": 1032}, locale="zh-CN", device_scale_factor=1
    )
    try:
        screen = Screen(context.new_page(), app)
        yield screen
        assert not screen.failures
        assert not screen.dialogs
    finally:
        context.close()


def test_pick_return_clear_and_append_only_new(ui):
    ui.open()
    p = ui.page
    ui.modal("viewPrevious", "previous")
    ui.modal("picker", "picker")
    assert p.locator("#modal [data-act=viewCurrent]").is_disabled()
    ui.slot(1).check()
    ui.slot(2).check()
    ui.modal("dismiss")
    ui.tap("#start [data-act=back]")
    ui.open()
    assert ui.slot(1).is_checked() and ui.slot(1).is_enabled() and ui.slot(2).is_checked()
    ui.slot(2).uncheck()
    ui.modal("clearPick")
    assert not ui.slot(1).is_checked()
    assert p.locator("#modal [data-act=download]").is_disabled()
    ui.download(1, 2)
    assert len(ui.events("get")) == 6
    directory = ui.s.session.current
    ui.modal("picker", "picker")
    for n in (1, 2):
        assert ui.slot(n).is_checked() and ui.slot(n).is_disabled()
    rect = ui.slot(1).bounding_box()
    ui.log.clear()
    p.mouse.click(rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2)
    assert ui.slot(1).is_checked() and ui.slot(1).is_disabled()
    assert not ui.log and p.locator("#modal [data-act=download]").is_disabled()
    ui.slot(3).check()
    ui.modal("clearPick")
    assert not ui.slot(3).is_checked() and ui.slot(1).is_checked()
    ui.download(3)
    assert ui.s.session.current == directory
    assert len(ui.events("get")) == 3 and p.locator("#batchRows button").count() == 3
    ui.modal("picker", "picker")
    ui.log.clear()
    ui.modal("viewCurrent", "batch")
    assert not ui.log
    ui.modal("backup", "batch")
    assert ui.s.session.last_export
    ui.modal("picker", "picker")
    ui.modal("rescan", "picker")
    assert all(not ui.slot(i).is_checked() and ui.slot(i).is_enabled() for i in (1, 2, 3))
    ui.download(4)
    next_dir = ui.s.session.current
    assert directory != next_dir
    ui.modal("picker", "picker")
    ui.modal("viewPrevious", "batch")
    assert ui.s.session.viewing == directory and ui.s.session.current == next_dir
    ui.modal("picker", "picker")
    assert not ui.s.session.viewing and ui.slot(4).is_disabled() and not ui.slot(3).is_checked()
    p.locator("#allSlots input").check()
    ui.modal("download", "batch")
    ui.modal("picker", "picker")
    assert p.locator("#pickRows input:checked:disabled").count() == 10
    for action in ("clearPick", "download"):
        assert p.locator(f"#modal [data-act={action}]").is_disabled()


def test_editor_then_send_undo_all_30_hashes(ui):
    ui.open()
    ui.download(1, 2, 3)
    before = ui.payloads()
    assert len(before) == 10 and sum(map(len, before.values())) == 30
    ui.modal("uploadList", "uploadList")
    assert ui.page.locator("#modal [data-act=preview]").is_disabled()
    ui.modal("batch", "batch")
    ui.edit()
    ui.page.keyboard.press("Escape")
    ui.wait("leave")
    ui.modal("resumeEdit", "edit")
    assert "6777" in ui.page.input_value("#editor")
    ui.modal("saveEdit", "files")
    assert ui.payloads() == before
    ui.log.clear()
    ui.modal("uploadList", "uploadList")
    assert ui.page.locator("#uploadRows input").count() == 1
    ui.modal("preview", "preview")
    ui.modal("cancelPreview", "uploadList")
    assert not ui.log
    ui.modal("preview", "preview")
    ui.modal("send", "batch")
    after = ui.payloads()
    assert ui.events("put") == [SECOND]
    assert [n for n in after if before[n] != after[n]] == [SECOND]
    assert ui.page.locator("#batchRows button").count() == 3
    assert not ui.page.locator("#modal [data-act=uploadList]").count()
    assert ui.page.locator("#modal [data-act=undo]").count() == 1
    ui.log.clear()
    ui.modal("undo", "preview")
    ui.modal("cancelPreview", "batch")
    assert not ui.log and ui.payloads() == after
    ui.modal("undo", "preview")
    ui.modal("send", "batch")
    assert ui.events("put") == [SECOND] and ui.payloads() == before
    ui.modal("picker", "picker")
    assert ui.page.locator("#pickRows input:disabled:checked").count() == 3
    ui.modal("rescan", "picker")
    ui.modal("viewPrevious", "batch")
    assert ui.page.evaluate("S.round.active.kind") == "restored"


def test_choose_a_backup_restore_just_the_edit(ui):
    ui.open()
    ui.download(1, 2, 3)
    ui.edit()
    ui.modal("saveEdit", "files")
    ui.modal("batch", "batch")
    ui.modal("backup", "batch")
    manual = ui.s.session.last_export
    ui.tap("#batchRows button:nth-child(2)", "files")
    ui.modal("askReset", "reset")
    ui.modal("reset", "files")
    ui.modal("batch", "batch")
    ui.modal("batchOptions", "batchOptions")
    ui.modal("restoreSelect", "restoreSelect")
    ui.tap(f'[data-act=chooseRestore][data-uid="{manual}"]', "uploadList")
    ui.modal("preview", "preview")
    assert ui.page.locator(".changes .localNote").count() == 1
    ui.modal("send", "batch")
    assert ui.events("put") == [SECOND]
    assert b"6777" in ui.s.edit_path(SECOND, "state.json").read_bytes()


def test_file_folder_zip_local_and_target_selection(ui, tmp_path):
    ui.open()
    p = ui.page
    folder = tmp_path / "source"
    folder.mkdir()
    a, b = folder / "08.json", folder / "09.json"
    a.write_bytes(b'{"example":"8"}\r\n')
    b.write_bytes(b'{"example":"9"}\r\n')
    z = tmp_path / "two.zip"
    with zipfile.ZipFile(z, "w") as archive:
        for f in (a, b):
            archive.write(f, "folder/" + f.name)
    out = tmp_path / "new.json"
    ui.dialogs = [("file", a), ("folder", folder), ("file", z), ("save", out), ("file", z)]
    ui.modal("localMenu")
    for kind, number in (("file", 1), ("folder", 2), ("zip", 2)):
        ui.tap(f"#modal [data-act=chooseSource][data-kind={kind}]")
        assert p.locator("#sourceList button").count() == number
    ui.modal("localRead", "edit")
    assert not p.locator("#modal [data-act=editSend]").count()
    assert not ui.s.session.active()
    p.fill("#editor", '{"example":"Edited"}\n')
    ui.modal("saveEdit")
    assert out.read_bytes() == b'{"example":"Edited"}\r\n'
    assert a.read_bytes() == b'{"example":"8"}\r\n'
    ui.modal("dismiss")
    ui.tap(".mainActions [data-act=picker]", "picker")
    ui.download(1, 2, 3)
    ui.modal("sources", "sources")
    ui.tap("#modal [data-act=chooseSource][data-kind=zip]")
    ui.tap("#sourceList button:nth-child(2)")
    p.select_option("#slotTarget", SECOND)
    p.select_option("#fileTarget", index=0)
    ui.modal("preparePlace", "place")
    ui.modal("cancelPlace", "sources")
    assert not p.evaluate("selectedFiles().length")
    ui.modal("preparePlace", "place")
    ui.modal("place", "files")
    assert p.evaluate("selectedFiles().map(s=>s.id)") == [SECOND]
    assert ui.s.edit_path(SECOND, "state.json").read_bytes() == b.read_bytes()
    ui.modal("askReset", "reset")
    ui.modal("reset", "files")
    assert not p.evaluate("selectedFiles().length")
    assert not ui.events("put")


def open_system(ui):
    ui.tap("[data-act=profile]")
    ui.tap("#popup .menuitem[data-act=settings][data-id=account]", "settings")
    ui.tap("#modal [data-act=settings][data-id=system]", "settings")


def test_change_storage_then_open_language_template(ui, tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr("xbox_transfer.languages.open_editor", opened.append)
    open_system(ui)
    ui.tap("#modal [data-act=settingRow][data-id=storage]")
    ui.modal("dropSetting")
    ui.page.keyboard.press("Escape")
    chosen = tmp_path / "备份目录"
    ui.dialogs = [("folder", None), ("folder", chosen)]
    old = ui.s.root
    ui.modal("pickRoot")
    assert ui.s.root == old
    ui.modal("pickRoot")
    assert ui.s.root == chosen and chosen.is_dir()
    ui.page.keyboard.press("Escape")
    ui.tap("#modal [data-act=settingRow][data-id=language]")
    ui.modal("dropSetting")
    options = ui.page.locator("#modal [data-act=changeChoice]")
    assert options.evaluate_all("nodes=>nodes.map(n=>n.dataset.value)") == ["zh-CN", "de", "en", "add"]
    assert "添加语言" in options.last.inner_text()
    ui.tap("#modal [data-act=changeChoice][data-value=add]")
    assert len(opened) == 1
    line = opened[0].read_text("utf8").splitlines()[0]
    assert line.startswith("// ") and str(ui.s.languages.directory) in line and "重启" in line
    ui.page.keyboard.press("Escape")
    ui.tap("#modal [data-act=settingRow][data-id=boot]")
    ui.modal("togglePref")
    assert not ui.s.lib.get("pref:autoConnect")
    ui.tap("#modal .closeSetting")
    ui.tap("[data-act=notify]")
    ui.tap("[data-act=systemNotices]", "settings")
    assert ui.page.evaluate("settingSub") == "notices"


@pytest.mark.parametrize(("code", "home"), [("en", "Home"), ("de", "Startseite")])
def test_language_switch_at_small_width(ui, code, home):
    p = ui.page
    p.set_viewport_size(dict(width=1065, height=690))
    open_system(ui)
    ui.tap("#modal [data-act=settingRow][data-id=language]")
    ui.modal("dropSetting")
    ui.tap(f'#modal [data-act=changeChoice][data-value="{code}"]')
    assert p.locator("[data-page=home]").first.inner_text().endswith(home)
    ui.tap("#modal .closeSetting")
    ui.open()
    ui.download(1)
    ui.modal("slotFiles", "files")
    assert p.locator("#modal [data-act=read]").count() == 3
    assert p.evaluate("document.documentElement.lang") == code
    assert "下载" not in p.evaluate("S.notifications[0].title")


@pytest.mark.parametrize("scale", [1, 1.25, 1.5, 1.75, 2])
def test_unread_count_ink_centered_on_red_badge(edge, scale):
    counts = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 17, 19, 23, 42, 53, 67, 78, 88, 90, 99, 104]
    page = edge.new_page(viewport={"width": 48 * len(counts), "height": 600}, device_scale_factor=scale)
    try:
        page.set_content(document())
        page.evaluate(
            """counts=>{
          document.querySelector('#start').replaceChildren()
          document.querySelector('#search').hidden=true
          const bar=document.querySelector('#end')
          bar.innerHTML=tool('notify','bell','Notifications')
          const btn=bar.firstChild
          const samples=counts.map((v,i)=>{
            S.notifications=Array.from({length:v},()=>({unread:true}))
            badge()
            const node=btn.cloneNode(true)
            Object.assign(node.style,{position:'absolute',top:'6px',left:(i*48+4)+'px'})
            return node
          })
          bar.replaceChildren(...samples)
        }""",
            counts,
        )
        page.evaluate("()=>document.fonts.ready")
        assert page.locator(".unread").all_text_contents() == [str(n) for n in counts[:-1]] + ["99+"]
        image = page.screenshot(clip=dict(x=0, y=0, width=48 * len(counts), height=48))
    finally:
        page.close()
    strip = Image.open(io.BytesIO(image)).convert("RGB")
    size = round(48 * scale)
    for index, count in enumerate(counts):
        box = strip.crop((size * index, 0, size * (index + 1), size))
        red = [
            (x, y)
            for y in range(size)
            for x in range(size)
            if (p := box.getpixel((x, y)))[0] - p[1] > 80 and p[0] > 138
        ]
        assert red, (scale, count)
        left, top = min(x for x, y in red), min(y for x, y in red)
        right, bottom = max(x for x, y in red), max(y for x, y in red)
        ink = [
            (x, y)
            for y in range(top, bottom + 1)
            for x in range(left, right + 1)
            if (p := box.getpixel((x, y)))[0] > 210 and p[1] > 119
        ]
        assert ink, (scale, count)
        dx = (min(x for x, y in ink) + max(x for x, y in ink) - left - right) / 2
        dy = (min(y for x, y in ink) + max(y for x, y in ink) - top - bottom) / 2
        assert max(abs(dx), abs(dy)) <= (0.5 if scale == 1 else 1), (count, scale, dx, dy)


def test_notification_queue_and_failed_action(ui):
    ui.open()
    ui.download(1)
    ui.modal("dismiss")
    ui.tap("[data-act=notify]")
    assert ui.page.locator(".note").count() >= 2
    ui.tap("#popup .note", "record")
    assert "Title ID" in ui.page.inner_text(".details")
    ui.modal("dismiss")
    ui.tap("[data-act=notify]")
    ui.tap("[data-act=readAll]")
    assert not ui.page.locator(".unread").count()
    ui.tap("[data-act=notify]")
    ui.page.evaluate("run('select',{key:'missing'})")
    ui.wait("error")
    assert "失败" in ui.page.inner_text("#dialogtitle")
    ui.modal("dismiss")
    ui.tap("[data-act=notify]")
    assert ui.page.locator(".note .error").count()
    ui.page.keyboard.press("Escape")
    ui.tap("#side [data-page=queue]")
    ui.tap("#main [data-act=queueFold]")
    ui.settle(".queueItems")
    assert ui.page.locator(".queueItems").bounding_box()["height"] < 2
    ui.tap("#main [data-act=queueFold]")
    ui.settle(".queueItems")
    ui.tap("#main [data-act=showNotice]", "record")
    assert ui.page.locator(".details").is_visible()


def test_home_library_picker_settings_geometry_and_hover(ui):
    p = ui.page
    p.mouse.move(400, 40)
    ui.settle(".resumeCard")
    assert ui.rect("#search") == [796, 7, 320, 34]
    assert ui.rect(".navlink") == [23, 72, 369, 56]
    assert ui.rect(".resumeCard") == [459, 128, 198, 198]
    assert ui.rect(".promocard") == [459, 428, 625, 352]
    p.locator(".resumeCard").first.hover()
    ui.settle(".resumeCard")
    assert ui.rect(".resumeCard")[2:] == [206, 206]
    assert p.locator(".resumeCard .cardText").first.evaluate("n=>getComputedStyle(n).opacity") == "1"
    p.locator("[data-act=notify]").hover()
    p.wait_for_selector("#tip:visible")
    assert "通知" in p.inner_text("#tip")
    ui.tap("#nav [data-page=library]")
    ui.settle(".gameCard")
    assert ui.rect(".gameCard") == [459, 308, 180, 276]
    assert ui.rect(".gameCard:nth-child(8)")[1] > ui.rect(".gameCard")[1]
    ui.tap("[data-act=collapse]")
    ui.settle("#side")
    assert ui.rect("#side")[2] == 83
    assert ui.rect(".gameCard")[0] == 152
    assert ui.rect(".gameCard:nth-child(8)")[1] == ui.rect(".gameCard")[1]
    ui.tap("[data-act=collapse]")
    ui.settle("#side")
    assert ui.rect("#side")[2] == 400
    ui.tap("#nav [data-page=home]")
    ui.open()
    ui.settle(".dialog")
    assert ui.rect(".dialog") == [544, 206, 832, 620]
    assert ui.rect(".pickList .search") == [576, 294, 415, 40]
    assert ui.rect(".pickrow") == [576, 410, 409, 72]
    assert ui.rect(".pickSide .primary") == [1023, 378, 321, 40]
    ui.modal("dismiss")
    open_system(ui)
    ui.settle(".settings")
    assert ui.rect(".settings") == [360, 75, 1200, 882]
    assert ui.rect(".settingRail")[2] == 320


def test_library_search_history_sort_views_and_context(ui):
    p = ui.page
    ui.tap("#nav [data-page=library]")
    total = p.locator(".gameCard").count()
    assert total == len(ui.s.games)
    ui.tap("[data-act=order]")
    ui.tap("[data-act=setorder][data-id=name]")
    assert ui.s.lib.get("pref:order") == "name"
    ui.tap("[data-act=filters]")
    ui.tap("[data-act=filterGroup][data-id=device]")
    ui.tap('[data-act=chooseFilter][data-value="PC"]')
    assert 0 < p.locator(".gameCard").count() < total
    ui.tap("#popup [data-act=clearFilters]")
    assert p.locator(".gameCard").count() == total
    ui.tap("[data-act=viewMenu]")
    ui.tap("[data-act=setview][data-id=list]")
    assert p.locator(".listrow").count() == total
    ui.tap("[data-act=libtab][data-id=recent]")
    assert p.locator(".recentrow").count()
    assert p.locator("[data-act=libtab]").count() == 3
    ui.tap("[data-act=libtab][data-id=all]")
    ui.tap("[data-act=sublib][data-id=pc]")
    assert 0 < p.locator(".listrow").count() < total
    ui.tap("[data-act=sublib][data-id=all]")
    ui.tap("[data-act=viewMenu]")
    ui.tap("[data-act=setview][data-id=grid]")
    p.locator(".gameCard").first.click(button="right")
    ui.tap("#popup [data-act=toggleFav]")
    ui.tap("[data-act=libtab][data-id=later]")
    assert p.locator(".gameCard").count() == 1
    p.keyboard.press("Control+f")
    p.fill("#query", "Cloud Trails")
    assert p.locator("#popup .itemrow").count() == 1
    p.keyboard.press("Enter")
    p.wait_for_selector("#main .gameCard")
    assert p.locator(".gameCard").count() == 1
    ui.tap("#main .gameCard")
    ui.tap("[data-act=gametab][data-id=more]")
    assert p.locator(".infogrid").count()
    ui.tap("#start [data-act=back]")
    ui.tap("#start [data-act=forward]")
    assert p.locator(".gamePage").is_visible()


def test_system_close_and_discard_protect_buffer(ui):
    ui.open()
    ui.download(1, 2)
    ui.edit()
    p = ui.page
    p.locator("#editor").evaluate("t=>t.setSelectionRange(2,8)")
    p.evaluate("window.requestClose()")
    ui.wait("exit")
    assert not ui.frames
    ui.modal("cancelExit", "edit")
    assert "6777" in p.input_value("#editor")
    assert p.locator("#editor").evaluate("t=>[t.selectionStart,t.selectionEnd]") == [2, 8]
    p.evaluate("window.requestClose()")
    ui.wait("exit")
    p.keyboard.press("Escape")
    ui.wait("edit")
    assert "6777" in p.input_value("#editor")
    p.evaluate("window.requestClose()")
    ui.modal("exit")
    assert ui.frames == ["close"] and not ui.events("put")


def test_window_double_click_minimize_and_close(ui):
    ui.page.mouse.dblclick(500, 22)
    ui.tap("#end [data-act=minimize]")
    ui.tap("#end [data-act=maximize]")
    ui.tap("#end [data-act=close]")
    assert ui.frames == ["maximize", "minimize", "maximize", "close"]


def test_interrupted_write_has_a_direct_read_only_check(ui):
    from xbox_transfer.model import Fault

    ui.open()
    ui.download(1, 2)
    ui.edit()
    ui.modal("editSend", "uploadList")
    ui.modal("preview", "preview")

    def lost(op, _):
        if op == "published":
            raise Fault("disconnect", "connection test")

    def interrupt(game):
        c = ui.backend(game)
        c.hook = lost
        return c

    ui.s.backend = interrupt
    ui.modal("send", "error")
    assert ui.events("put") == [SECOND]
    assert "待核对" in ui.page.inner_text("#dialogtitle")
    assert SECOND in ui.page.inner_text("#modal .details")
    ui.s.backend = ui.backend
    ui.log.clear()
    ui.modal("check", "check")
    assert "已核实" in ui.page.inner_text("#modal .details")
    assert ui.events("get") and not ui.events("put") and not ui.events("lock")
    ui.modal("batch", "batch")


def test_client_error_delivered_to_inbox(ui):
    ui.page.evaluate("captureFailure(new TypeError('private editor content'),'library')")
    ui.wait("error")
    item = ui.page.evaluate("S.notifications[0]")
    assert item["status"] == "error" and item["operation"] == "clientError"
    assert "TypeError" in item["diagnostics"] and "private editor" not in item["diagnostics"]


def test_copy_from_another_downloaded_slot_only_to_local_file(ui):
    ui.open()
    ui.download(1, 2, 3)
    before = ui.payloads()
    ui.modal("sources", "sources")
    ui.tap("#modal [data-act=chooseSource][data-kind=batch]")
    assert ui.page.locator("#sourceList button").count() == 9
    ui.page.fill("#sourceQuery", "Slot02")
    assert ui.page.locator("#sourceList button").count() == 3
    assert ui.page.locator("#modal [data-act=preparePlace]").is_disabled()
    ui.tap("#sourceList button")
    ui.page.select_option("#slotTarget", THIRD)
    ui.modal("preparePlace", "place")
    assert SECOND in ui.page.inner_text("#modal .details") and THIRD in ui.page.inner_text("#modal")
    ui.modal("place", "files")
    assert (
        ui.s.edit_path(THIRD, "state.json").read_bytes() == ui.s.edit_path(SECOND, "state.json").read_bytes()
    )
    assert ui.payloads() == before and not ui.events("put")
    assert ui.page.evaluate("selectedFiles().map(s=>s.id)") == [THIRD]


def change_size(ui, width, height):
    p = ui.page
    p.set_viewport_size({"width": width, "height": height})
    p.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))")


def test_responsive_home_library_and_rail(ui):
    p = ui.page
    ui.settle(".resumeCard")
    p.mouse.move(298, 27)
    samples = [
        (1065, 600, 3, 3, 384, 157, 201),
        (1111, 730, 3, 3, 385, 161, 215),
        (1112, 730, 4, 4, 385, 162, 162),
        (1311, 730, 4, 4, 392, 163, 202),
        (1312, 730, 5, 5, 392, 163, 163),
        (1352, 809, 5, 5, 394, 165, 168),
        (1545, 730, 5, 5, 410, 177, 198),
        (1546, 730, 5, 6, 410, 177, 168),
        (1570, 918, 5, 6, 414, 179, 168),
        (1657, 730, 5, 6, 425, 184, 176),
        (1658, 713, 6, 6, 425, 184, 177),
        (1763, 730, 6, 6, 438, 194, 192),
        (1764, 730, 6, 7, 438, 194, 168),
        (1920, 1032, 6, 7, 459, 198, 180),
        (864, 1488, 4, 4, 117, 163, 163),
    ]
    p.fill("#query", "Cloud")
    for w, h, cap, _cols, x, card, _cell in samples:
        change_size(ui, w, h)
        assert p.locator(".resumeCard").count() == len(ui.s.games)
        assert p.evaluate("Number(document.body.style.getPropertyValue('--cap'))") == cap, (w, h)
        bx, by, size, _ = ui.rect(".resumeCard")
        assert abs(bx - x) <= 1 and abs(size - card) <= 1, (w, bx, x, size, card)
        assert by == (112 if w < 1065 else 128)
        assert p.locator(".home .ribbon").first.locator(".next").is_visible(), w
        assert p.input_value("#query") == "Cloud" and p.evaluate("document.activeElement.id==='query'")
        assert p.locator("#popup.searchmenu").is_visible()
        assert p.locator("#start [data-act=collapse]").is_visible() == (w >= 1065)
    p.keyboard.press("Escape")
    ui.tap("#nav [data-page=library]")
    ui.settle(".gameCard")
    for w, h, _cap, cols, x, _card, cell in samples:
        change_size(ui, w, h)
        bx, by, size, _ = ui.rect(".gameCard>.art")
        assert abs(bx - x) <= 1 and abs(size - cell) <= 1, (w, bx, x, size, cell)
        assert by == (224 if w < 1065 else 240 if w < 1320 else 242) + 66, (w, by)
        assert ui.rect(f".gameCard:nth-child({cols})")[1] == by
        assert ui.rect(f".gameCard:nth-child({cols + 1})")[1] > by
    change_size(ui, 1920, 1032)
    ui.tap("#start [data-act=collapse]")
    ui.settle("#side")
    for w in (864, 1400, 720, 1920):
        change_size(ui, w, 800)
        assert ui.rect("#side")[2] == 83
    assert ui.s.lib.get("pref:collapsed")
    assert ui.rect(".gameCard:nth-child(8)")[1] == ui.rect(".gameCard")[1]


def test_responsive_editor_picker_and_round_survive_resize(ui):
    ui.open()
    ui.slot(1).check()
    ui.slot(2).check()
    token = ui.s.session.token
    p = ui.page
    for w, h in [(720, 520), (865, 1488), (1065, 600), (1920, 1032)]:
        change_size(ui, w, h)
        assert ui.slot(1).is_checked() and ui.slot(2).is_checked()
        assert ui.s.session.token == token
        ui.settle(".dialog")
        x, y, width, height = ui.rect(".dialog")
        assert x >= 0 and y >= 0 and x + width <= w and y + height <= h
        assert p.locator("#pickRows").evaluate("n=>n.clientHeight>60")
        name = p.locator(".pickSide h3").first
        assert name.inner_text() == "Cloud Trails"
        assert name.evaluate("n=>n.clientHeight>=20 && n.scrollHeight<=n.clientHeight")
        if h <= 715:
            p.evaluate("toast('Cloud Trails '.repeat(30))")
            assert p.locator("#toast").evaluate(
                "n=>n.getBoundingClientRect().top>=document.querySelector('.dialog').getBoundingClientRect().bottom"
            )
            p.evaluate("document.querySelector('#toast').hidden=true")
    ui.modal("download", "batch")
    ui.modal("picker", "picker")
    change_size(ui, 720, 520)
    assert ui.slot(1).is_disabled() and ui.slot(2).is_disabled()
    ui.slot(3).check()
    ui.log.clear()
    change_size(ui, 1065, 600)
    ui.modal("download", "batch")
    assert len(ui.events("get")) == 3
    ui.edit()
    for w, h in [(864, 1488), (720, 520), (1352, 809), (1920, 1032)]:
        change_size(ui, w, h)
        assert "6777" in p.input_value("#editor")
        assert ui.s.session.token == token
    assert not ui.events("put")
    ui.modal("saveEdit", "files")
    assert p.evaluate("selectedFiles().map(s=>s.id)") == [SECOND]


def test_dynamic_detail_actions(ui):
    ui.detail()
    ui.settle(".gameHead")
    for w, h, left, top, below in [
        (1065, 600, 384, 329, True),
        (1065, 819, 384, 329, True),
        (1127, 730, 386, 341, True),
        (1128, 730, 386, 353, True),
        (1312, 730, 392, 388, True),
        (1320, 730, 392, 389, False),
        (1352, 809, 394, 395, False),
        (1920, 1032, 459, 494, False),
    ]:
        change_size(ui, w, h)
        x, y, bw, bh = ui.rect(".mainActions .primary")
        assert abs(x - left) <= 1 and abs(y - top) <= 1 and bh == 56, (w, x, y)
        ix, iy, iw, ih = ui.rect(".identitycard")
        if below:
            assert abs(ix - x) <= 1 and iy == y + bh + 32
        else:
            assert ix > x + bw and abs(iy + ih - y - bh) <= 1


def test_additional_viewports_no_clipping_or_stale_search(ui):
    page = ui.page
    ui.settle(".resumeCard")
    sizes = [
        (720, 520),
        (800, 600),
        (864, 1488),
        (960, 960),
        (1064, 780),
        (1279, 720),
        (1440, 900),
        (1536, 864),
        (1920, 1032),
        (2560, 1440),
        (3440, 1440),
        (3840, 2160),
    ]
    for w, h in sizes:
        change_size(ui, w, h)
        issues = page.evaluate("""()=>{
            const rect=selector=>document.querySelector(selector).getBoundingClientRect();
            return [rect('#start').right>rect('#search').left,rect('#end').left<rect('#search').right,
            rect('.resumeCard').right>innerWidth,rect('.resumeCard').left<rect('#side').right,
            rect('#queue').bottom>innerHeight,rect('#side').height+48!==innerHeight,
            document.querySelector('.ribbon .track').scrollLeft>0]
        }""")
        assert not any(issues), (w, h, issues)
    ui.tap("#nav [data-page=library]")
    ui.settle(".gameCard")
    for w, h in reversed(sizes):
        change_size(ui, w, h)
        assert page.evaluate("""()=>[...document.querySelectorAll('.gameCard,.circlebar,.page>.bar')].every(n=>{
            const r=n.getBoundingClientRect()
            return r.left>=document.querySelector('#side').getBoundingClientRect().right&&r.right<=innerWidth+1&&n.clientWidth>0
        })"""), (w, h)
    open_system(ui)
    ui.settle(".settings")
    for w, h in sizes[:7]:
        change_size(ui, w, h)
        for selector in (".settingRail", ".settingContent", ".settings"):
            x, y, width, height = ui.rect(selector)
            assert x >= 0 and y >= 0 and x + width <= w + 1 and y + height <= h + 1
    ui.modal("dismiss")


def test_first_fetch_and_download_only_home(ui):
    p = ui.page
    ui.s.lib.put(ui.s.acquired_key, "")
    p.evaluate("async()=>{await run('state'); render()}")
    assert p.locator(".home .emptyTile").count() == 3
    assert p.locator(".home h1,.home h2").all_inner_texts() == ["已获取", "操作", "历史记录"]
    assert "现在获取" in p.locator(".resumeCard").inner_text()
    assert "等待下载至本地" in p.locator(".promocard").inner_text()
    assert "暂无" in p.locator(".wideCard").inner_text()
    assert p.locator(".home .arrow:visible").count() == 0 and not ui.log
    ui.tap(".resumeCard")
    assert p.locator(".resumeCard").count() == len(ui.s.games)
    assert p.locator(".home .promocard").count() == 1
    assert not p.locator("#sideItems .sideitem").count()
    assert p.locator(".home .promocard").get_attribute("data-act") is None
    ui.tap(".resumeCard", "picker")
    assert p.evaluate("route.id") == "home"
    assert not p.locator(
        "#modal [data-act=viewCurrent],#modal [data-act=viewPrevious],#modal [data-act=localMenu]"
    ).count()
    ui.slot(2).check()
    ui.modal("dismiss")
    ui.tap(".resumeCard", "picker")
    assert ui.slot(2).is_checked() and ui.slot(2).is_enabled()
    ui.modal("download")
    assert p.evaluate("dialogState===null && route.id==='home'")
    assert p.locator(".promocard[data-act=operate]").count() == 1
    assert "已下载" in p.inner_text(".wideCard")
    assert "上次下载" in p.inner_text("#sideItems")
    ui.tap(".resumeCard", "picker")
    assert ui.slot(2).is_checked() and ui.slot(2).is_disabled()
    assert ui.slot(3).is_enabled()
    ui.slot(3).check()
    ui.modal("download")
    assert len(ui.events("get")) == 6
    ui.tap(".promocard", "batch")
    assert p.evaluate("S.round.active.slots.length") == 2
    assert p.evaluate("route.id") == "home"
    ui.edit()
    ui.modal("saveEdit", "files")
    ui.modal("dismiss")
    assert p.locator(".home .wideCard").count() == 1
    assert "已保存" in p.inner_text(".home .wideCard")
    assert "上次保存" in p.inner_text("#sideItems")
    ui.tap("#query")
    assert p.locator("#popup h3").inner_text() == "历史记录"
    assert "上次保存" in p.inner_text("#popup")
    p.keyboard.press("Escape")
    ui.tap("[data-page=tools]")
    assert p.locator(".shelf .promocard").count() == 6
    assert "已保存" in p.inner_text(".shelf .wideCard")
    assert p.locator(".shelf h2").inner_text() == "历史记录"
    assert not ui.events("put")


def test_mark2_carousels_wheel_drag_steps_and_edges(ui):
    p = ui.page
    for key in list(ui.s.games)[:11]:
        ui.s.open_game(key)
        ui.s.scan()
        ui.s.download(ui.s.session.token, [FIRST])
    p.evaluate("async()=>{await run('state'); render()}")
    ui.settle(".home")
    for shelf in ("acquired", "operations", "history"):
        host = p.locator(f"[data-shelf={shelf}]")
        track = host.locator(".track")
        host.scroll_into_view_if_needed()
        ui.settle(".home")
        rect = track.bounding_box()
        x, y = round(rect["x"] + rect["width"] * 0.6), round(rect["y"] + rect["height"] / 2)
        p.mouse.move(x, y)
        p.mouse.wheel(0, 157)
        p.wait_for_function("t => t.scrollLeft > 0 && !t.glide", arg=track.element_handle(), timeout=2000)
        pos = track.evaluate("t=>t.scrollLeft")
        assert 140 < pos < 180, (shelf, pos)
        p.mouse.down()
        p.mouse.move(x - 203, y, steps=12)
        p.mouse.up()
        p.wait_for_timeout(100)
        assert abs(track.evaluate("t=>t.scrollLeft") - pos - 203) <= 1
        assert p.evaluate("route.id==='home' && !dialogState")
        track.evaluate("t=>t.scrollLeft=0")
        p.wait_for_timeout(120)
        assert host.locator(".prev").is_hidden()
        step = track.evaluate("""t=>{
           const dx=t.children[1].offsetLeft-t.children[0].offsetLeft;
           const n=Array.from(t.children).filter(x=>x.offsetLeft+x.offsetWidth<=
             t.parentElement.clientWidth+t.firstElementChild.offsetLeft+1).length;
           return Math.max(1,n-1)*dx
        }""")
        p.mouse.move(x, y)
        host.locator(".next").click()
        p.wait_for_timeout(760)
        pos = track.evaluate("t=>t.scrollLeft")
        assert abs(step - pos) < 5, (shelf, pos, step)
        host.locator(".prev").click()
        p.wait_for_timeout(740)
        assert track.evaluate("t=>t.scrollLeft") < 2
        track.evaluate("t=>t.scrollLeft=t.scrollWidth")
        p.wait_for_timeout(100)
        assert host.locator(".next").is_hidden()
    assert p.evaluate("!dialogState && route.id==='home'")


def test_backup_grid_exact_batch_and_recent_order(ui):
    p = ui.page
    first, second = list(ui.s.games)[:2]
    uids = []
    for key in (first, second):
        ui.s.open_game(key)
        ui.s.scan()
        ui.s.download(ui.s.session.token, [FIRST])
        uids.append(ui.s.session.current)
    ui.s.open_game(first)
    newest = ui.s.backup().name
    p.evaluate("async()=>{await run('state'); render()}")
    ui.tap("#nav [data-page=backups]")
    assert p.locator(".shelf .tab").all_inner_texts() == ["最近备份", "所有备份"]
    assert not p.locator(".shelf .ribbon").count()
    assert p.locator(".shelf .gamegrid").count() == 1
    keys = p.locator(".shelf .gameCard").evaluate_all("nodes=>nodes.map(n=>n.dataset.uid)")
    assert keys == [newest, uids[1]]
    ui.tap("[data-act=backTab][data-id=all]")
    keys = p.locator(".shelf .gameCard").evaluate_all("nodes=>nodes.map(n=>n.dataset.uid)")
    assert keys == [newest, uids[1], uids[0]]
    for uid in keys:
        ui.tap(f".gameCard[data-uid='{uid}']", "batch")
        assert p.evaluate("S.round.active.uid") == uid
        ui.modal("dismiss")
    assert p.evaluate("route.id") == "backups"


def test_library_uses_actual_counts_dates_and_todo(ui):
    p = ui.page
    s = ui.s
    games = list(s.games.values())
    for g, count in zip(games[:4], [0, 2, 0, None], strict=True):
        s.lib.count_saves(g, count, "http_500" if count is None else "")
    s.open_game(games[2].key)
    s.scan()
    s.download(s.session.token, [FIRST])
    s.lib.count_saves(games[2], 0)
    s.backup()
    s.lib.event(games[1], "发送存档", "已验证")
    p.evaluate("async()=>{await run('state'); render()}")
    ui.tap("[data-page=library]")
    assert p.locator(".tabs .tab").all_inner_texts() == ["全部游戏", "最近玩过的游戏", "待办清单"]
    cards = p.locator(".gameCard .saveCounts").all_inner_texts()
    assert cards[:4] == [
        "无存档",
        "云存档：2 · 本地备份：0",
        "云存档：0 · 本地备份：2",
        "云存档查询失败 · 本地备份：0",
    ]
    ui.tap("[data-act=hideEmpty]")
    assert p.locator(".gameCard").count() == len(games) - 1
    assert p.locator(".gameCard").first.get_attribute("data-key") == games[1].key
    assert p.locator("[data-act=hideEmpty]").get_attribute("aria-pressed") == "true"
    for criterion, index in [("backupDate", 2), ("downloadDate", 2), ("uploadDate", 1)]:
        ui.tap("[data-act=order]")
        ui.tap(f"[data-act=setorder][data-id={criterion}]")
        assert p.locator(".gameCard").first.get_attribute("data-key") == games[index].key
        ui.tap("[data-act=order]")
        ui.tap("[data-act=reverse]")
        assert p.locator(".gameCard").first.get_attribute("data-key") == games[index].key
    p.locator(".gameCard").first.click(button="right")
    assert "加入待办清单" in p.inner_text("#popup")
    ui.tap("#popup [data-act=toggleFav]")
    ui.tap("[data-act=libtab][data-id=later]")
    assert p.locator(".gameCard").count() == 1
    ui.tap(".gameCard")
    assert p.locator("[data-act=toggleFav]").get_attribute("aria-label") == "移出待办清单"
    ui.tap("#nav [data-page=tools]")
    ui.tap("[data-act=toolsTab][data-id=later]")
    assert p.locator(".gameCard").count() == 1


@pytest.mark.parametrize("lang", ["en", "de", "zh-CN"])
def test_mark2_controls_at_different_widths(ui, lang):
    p = ui.page
    ui.s.lib.put(ui.s.acquired_key, "")
    p.evaluate("async code=>{await run('preferences',{name:'language',value:code});render()}", lang)
    tr = ui.s.languages.current["strings"]

    def word(key):
        return tr.get(key, key)

    assert p.locator(".home h1,.home h2").all_inner_texts() == [
        word(k) for k in ("已获取", "操作", "历史记录")
    ]
    assert word("现在获取") in p.inner_text(".resumeCard")
    assert word("暂无") in p.inner_text(".wideCard")
    assert word("等待下载至本地") in p.inner_text(".promocard")
    ui.tap("#query")
    assert p.locator("#popup h3").inner_text() == word("历史记录")
    p.keyboard.press("Escape")
    ui.tap("#end [data-act=profile]")
    ui.tap("#popup [data-act=profileSection]")
    assert not p.locator("#popup [data-act=switchMode]").count()
    ui.tap("#popup [data-act=settings][data-id=devices]")
    assert p.locator("[data-act=settingRow]").count() == 3
    ui.tap("#modal .closeSetting")
    ui.tap("#nav [data-page=library]")
    assert p.locator(".tabs .tab").all_inner_texts() == [
        word(k) for k in ("全部游戏", "最近玩过的游戏", "待办清单")
    ]
    for w, h in [(720, 520), (1065, 600), (1120, 760), (1440, 900), (1920, 1032), (2560, 1440)]:
        change_size(ui, w, h)
        for selector in [
            ".bar",
            ".bar .sort",
            ".hideEmpty",
            ".gameCard .saveCounts",
            ".gameCard .meta",
            ".pills",
        ]:
            overflow = p.locator(selector).first.evaluate(
                "n=>[n.scrollWidth-n.clientWidth,n.scrollHeight-n.clientHeight]"
            )
            assert max(overflow) <= 1, (lang, w, selector, overflow)
        assert p.locator(".hideEmpty").get_attribute("aria-label") == word("隐藏无存档的游戏")
    ui.tap("[data-act=order]")
    assert all(word(k) in p.inner_text("#popup") for k in ("备份日期", "下载日期", "上传日期"))
    p.keyboard.press("Escape")
    ui.tap("#nav [data-page=backups]")
    assert p.locator(".shelf .tab").all_inner_texts() == [word(k) for k in ("最近备份", "所有备份")]


@pytest.mark.parametrize(
    "code,singular,plural",
    [
        ("zh-CN", ["1 个批次", "1 个容器", "1 个文件", "1 款游戏", "1 个存档？"], ["2 个批次", "2 个容器"]),
        ("en", ["1 batch", "1 container", "1 file", "1 game", "1 save?"], ["2 batches", "2 containers"]),
        (
            "de",
            ["1 Sicherung", "1 Container", "1 Datei", "1 Spiel", "1 Spielstand?"],
            ["2 Sicherungen", "2 Container"],
        ),
    ],
)
def test_singular_counts_in_each_language(ui, code, singular, plural):
    counts = ui.page.evaluate(
        """async code => {
            await run("preferences", {name:"language", value:code});
            const labels = [" 个批次"," 个容器"," 个文件"," 款游戏"," 个存档？"];
            return [labels.map(unit => quantity(1,unit)),[quantity(2,labels[0]),batchCount({count:2})]]
        }""",
        code,
    )
    assert counts == [singular, plural]


def test_wheel_accumulates_reverses_and_respects_reduced_motion(ui):
    t = ui.page.locator(".home [data-shelf=acquired] .track")
    ui.settle(".home")
    values = t.evaluate(
        """async t => {
          const wheel = (deltaY, deltaX = 0) => !t.dispatchEvent(new WheelEvent(
            'wheel', {deltaY, deltaX, cancelable: true, bubbles: true}
          ));
          const frame = () => new Promise(requestAnimationFrame);
          document.body.classList.remove('reduced');
          const edge = wheel(-100);
          wheel(100);
          const initial = t.scrollLeft;
          wheel(100);
          wheel(100);
          const goal = t.glide.goal;
          const offsets = [];
          while (t.glide && offsets.length < 120) {
            await frame();
            offsets.push(t.scrollLeft)
          }
          wheel(150);
          wheel(0, -100);
          const reverse = t.glide.goal;
          document.body.classList.add('reduced');
          wheel(-50);
          return {edge, initial, goal, offsets, reverse, reduced: t.scrollLeft, moving: !!t.glide}
        }"""
    )
    assert not values["edge"] and values["initial"] == 0 and 300 < values["goal"] <= 525
    samples = values["offsets"]
    assert samples == sorted(samples) and len(set(samples)) > 2
    assert abs(samples[-1] - values["goal"]) <= 1
    assert abs(values["reverse"] - samples[-1] + 100) <= 1
    assert not values["moving"] and abs(values["reduced"] - samples[-1] + 50) <= 1
