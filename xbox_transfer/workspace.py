from __future__ import annotations

import contextlib
import re
import shutil
import tempfile
import time
import uuid
import zipfile
import zlib
from pathlib import Path

from .model import (
    Fault,
    Game,
    Manifest,
    atomic,
    file_sha,
    inside,
    now,
    read,
    replace_ready,
    require,
    save,
    sha,
    slug,
    stamp,
)

INDEX = "xbox-transfer.json"
DOWNLOADS = ("download", "readback", "restored")
LABELS = {
    "download": "自选下载",
    "backup": "手动备份",
    "readback": "上传后回读",
    "before": "上传前备份",
    "restored": "恢复后回读",
    "import": "导入备份",
    "draft": "操作前本地副本",
}


def display_slot(game, name, raw):
    result = {"label": str(raw or name)}
    if (
        game is None
        or game.env != "xbox"
        or game.title != "2035456122"
        or game.pfn.casefold() != "rockstargamesinc.28872443d20a7_k2ss7vbb13xte"
    ):
        return result
    match = re.fullmatch(r"SARC00(0[0-9]|1[0-5]),savedGame", name, re.I)
    if match:
        index = int(match[1])
        result["label"] = "自动存档" if index == 15 else f"手动存档 {index + 1}"
        result["knownSlot"] = True
        if raw not in (None, "", name, name.split(",")[0], result["label"]):
            result["originalLabel"] = str(raw)
    return result


def info(entry, game=None):
    name = entry["fileName"]
    return {
        "id": name,
        **display_slot(game, name, entry.get("displayName")),
        "time": str(entry.get("clientFileTime") or entry.get("lastModified") or ""),
        "size": entry.get("size") if type(entry.get("size")) is int else None,
        "writable": bool(entry.get("etag") and name.lower().endswith(",savedgame")),
    }


def index_version(entry, cloud):
    if entry.get("etag"):
        return "etag:" + entry["etag"]
    return "manifest:" + cloud.manifest(entry["fileName"]).version


def current(cloud, name, entry):
    return cloud.manifest(name, entry.get("etag") or "")


def read_slot(cloud, entry, expected, progress=None):
    name = entry["fileName"]
    m = current(cloud, name, entry)
    if expected:
        version = "etag:" + m.etag if expected.startswith("etag:") else "manifest:" + m.version
        require(version == expected, "stale", "该存档在列表生成后已经变化，请刷新列表。", name)
    parts = m.parts
    require(parts or entry.get("size") == 0, "empty", "该容器没有可以下载的文件。", name)

    def contents():
        for i, part in enumerate(parts, 1):
            stage = f"{name} · 文件 {i}/{len(parts)} · {part.name}"
            if progress:
                progress(stage)
            try:
                data = cloud.content(part)
            except Fault as e:
                raise e.at(stage) from e
            require(part.size is None or part.size == len(data), "truncated", "下载的文件不完整。", stage)
            yield part.name, data
            del data
        require(
            current(cloud, name, entry).version == m.version,
            "changed",
            "下载过程中云存档发生变化，本次下载未合并。",
            name,
        )

    return m, contents()


def slot_dir(entry):
    return (
        slug(entry.get("displayName") or entry["fileName"], 22) + "-" + sha(entry["fileName"].encode())[:16]
    )


def local_name(i, name):
    return f"{i:03d}-" + slug(name, 60)


def record_slot(folder, entry, m, files):
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "original").mkdir()
    (folder / "editable").mkdir()
    items = []
    for n, (name, content) in enumerate(files):
        leaf = local_name(n, name)
        (folder / "original" / leaf).write_bytes(content)
        (folder / "editable" / leaf).write_bytes(content)
        items.append(dict(name=name, size=len(content), sha=sha(content)))
        del content
    return dict(entry=entry, manifest=m.raw, etag=m.etag, files=items)


def location(root, slot, n, edited=False):
    leaf = local_name(n, slot["files"][n]["name"])
    role = "editable" if edited else "original"
    return inside(root, f"slots/{slot_dir(slot['entry'])}/{role}/{leaf}")


def load(root: Path, game: Game, *, full=False):
    b = read(inside(root, INDEX))
    require(
        isinstance(b, dict) and b.get("schema") == 2 and Game.parse(b.get("game")).scope == game.scope,
        "scope",
        "备份与当前的账号、游戏或存储环境不一致。",
    )
    require(
        isinstance(b.get("slots"), dict) and bool(b["slots"]) and isinstance(b.get("uid"), str),
        "index",
        "备份索引为空或已经损坏。",
    )
    try:
        for key, item in b["slots"].items():
            require(item["entry"]["fileName"] == key, "entry", "存档目录和索引不一致。")
            m = Manifest(item["etag"], item["manifest"])
            files = item["files"]
            require(
                isinstance(files, list)
                and (files or item["entry"].get("size") == 0)
                and [a["name"] for a in files] == [p.name for p in m.parts]
                and isinstance(item["etag"], str),
                "metadata",
                "存档清单和文件信息不匹配。",
            )
            for n, f in enumerate(files):
                original = location(root, item, n)
                edited = location(root, item, n, True)
                require(
                    original.is_file() and original.stat().st_size == f["size"] and edited.is_file(),
                    "incomplete",
                    "本地存档文件缺失或不完整。",
                    key + " · " + f["name"],
                )
                if full:
                    require(
                        file_sha(original) == f["sha"],
                        "checksum",
                        "原始备份的文件校验失败。",
                        key + " · " + f["name"],
                    )
    except (AttributeError, KeyError, TypeError, ValueError, IndexError) as e:
        raise Fault("index", "无法识别备份清单。") from e
    return b


def describe(root, game):
    b = load(root, game)
    result = []
    for name, slot in b["slots"].items():
        summary = info(slot["entry"], game)
        files = []
        for i, row in enumerate(slot["files"]):
            path = location(root, slot, i, True)
            files.append(
                dict(
                    name=row["name"],
                    size=path.stat().st_size,
                    originalSize=row["size"],
                    changed=file_sha(path) != row["sha"],
                )
            )
        summary.update(
            files=files,
            size=sum(f["size"] for f in files),
            changed=any(f["changed"] for f in files),
            writable=bool(slot["etag"]) and name.lower().endswith(",savedgame"),
        )
        result.append(summary)
    return dict(uid=b["uid"], time=b["updated"], kind=b["kind"], path=str(root), slots=result)


def prepare_batch(g, kind, parent=""):
    t = now()
    return dict(
        game=g.identity(), schema=2, uid=stamp(), kind=kind, started=t, updated=t, slots={}, parent=parent
    )


def save_batch(root, b):
    b["updated"] = now()
    save(root / INDEX, b)


def new_location(base, kind):
    return base / ("downloads" if kind in DOWNLOADS else "backups")


def rename_staged(source, dest):
    for delay in (0, 0.035, 0.1, 0.25, 0.55):
        if delay:
            time.sleep(delay)
        try:
            return source.rename(dest)
        except PermissionError as exc:
            if (
                getattr(exc, "winerror", None) not in (5, 32, 33)
                or dest.exists()
                or not source.exists()
                or delay == 0.55
            ):
                raise


def seal(staging, base, b, game, library):
    save_batch(staging, b)
    load(staging, game, full=True)
    target = new_location(base, b["kind"]) / b["uid"]
    target.parent.mkdir(parents=True, exist_ok=True)
    require(not target.exists(), "exists", "备份目录已存在。")
    rename_staged(staging, target)
    try:
        library.register(target, b)
    except BaseException:
        rename_staged(target, staging)
        raise
    return target


@contextlib.contextmanager
def staging(base):
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".incoming-", dir=base, ignore_cleanup_errors=True) as d:
        yield Path(d) / "batch"


def check_names(names, valid):
    require(
        isinstance(names, list)
        and names
        and all(isinstance(n, str) for n in names)
        and len(set(names)) == len(names)
        and set(names) <= set(valid),
        "selection",
        "请从当前列表中选择有效且不重复的存档。",
    )


def put_download(cloud, base, library, selection, versions, existing=None, progress=None):
    g = cloud.game
    check_names(selection, versions)
    b = load(existing, g, full=True) if existing else prepare_batch(g, "download")
    fresh = [x for x in selection if x not in b["slots"]]
    require(fresh, "repeat", "所选存档都已下载，请选择新的存档。")
    entries = cloud.entries()
    require(set(fresh) <= entries.keys(), "gone", "云存档列表已改变，请刷新后重试。")
    for k in fresh:
        require(
            index_version(entries[k], cloud) == versions[k], "stale", "所选存档版本已改变，请刷新列表。", k
        )
    base = existing.parent.parent if existing else base
    with staging(base) as temp:
        for index, k in enumerate(fresh, 1):
            if progress:
                progress(f"下载 {index}/{len(fresh)} · {k}")
            try:
                m, files = read_slot(cloud, entries[k], versions[k], progress)
                b["slots"][k] = record_slot(temp / "slots" / slot_dir(entries[k]), entries[k], m, files)
            except Fault as e:
                raise e.at(f"容器 {index}/{len(fresh)} · {k}") from e
        latest = cloud.entries()
        for k in fresh:
            require(
                k in latest and index_version(latest[k], cloud) == versions[k],
                "stale",
                "完成下载时所选存档已变化，本次未合并。",
                k,
            )
        if not existing:
            return seal(temp, base, b, g, library)
        prior = (existing / INDEX).read_bytes()
        moved = []
        try:
            for k in fresh:
                subdir = "slots/" + slot_dir(entries[k])
                dst = inside(existing, subdir)
                require(not dst.exists(), "exists", "追加目标已存在，已保留原文件。")
                rename_staged(temp / subdir, dst)
                moved.append((dst, temp / subdir))
            save_batch(existing, b)
            load(existing, g, full=True)
            library.register(existing, b)
        except BaseException:
            atomic(existing / INDEX, prior)
            for path, back in reversed(moved):
                rename_staged(path, back)
            raise
        return existing


def duplicate(root, base, g, library, kind="backup", *, originals_only=False):
    old = load(root, g, full=True)
    batch = prepare_batch(g, kind, old["uid"])
    batch["slots"] = old["slots"]
    with staging(base) as temp:
        for slot in old["slots"].values():
            for n, _ in enumerate(slot["files"]):
                for edit in (False, True):
                    src = location(root, slot, n, edit and not originals_only)
                    target = location(temp, slot, n, edit)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, target)
        return seal(temp, base, batch, g, library)


def swap_file(folder, game, container, filename, source):
    b = load(folder, game, full=True)
    require(container in b["slots"], "slot", "请先下载目标存档。")
    slot = b["slots"][container]
    for i, part in enumerate(slot["files"]):
        if part["name"] == filename:
            dest = location(folder, slot, i, True)
            src = Path(source) if source else location(folder, slot, i)
            require(src.is_file(), "missing", "找不到所选文件。")
            if src.resolve() != dest.resolve():
                atomic(dest, src.read_bytes())
            return
    raise Fault("file", "在目标容器里找不到这个文件。")


def export_zip(root: Path, game: Game, to: Path):
    b = load(root, game, full=True)
    require(not to.resolve().is_relative_to(root.resolve()), "self", "请将备份包保存到批次目录之外。")
    contents = [root / INDEX]
    for slot in b["slots"].values():
        for n in range(len(slot["files"])):
            contents.extend(location(root, slot, n, k) for k in (False, True))
    tmp = to.with_name("." + uuid.uuid4().hex + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "x", zipfile.ZIP_DEFLATED, compresslevel=4) as arc:
            for path in contents:
                arc.write(path, path.relative_to(root).as_posix())
        with zipfile.ZipFile(tmp, "r") as arc:
            require(arc.testzip() is None, "zip", "导出的压缩包校验失败。")
        replace_ready(tmp, to)
    finally:
        tmp.unlink(missing_ok=True)


def import_zip(source: Path, base: Path, game: Game, library):
    from . import legacy

    with staging(base) as temp:
        try:
            with zipfile.ZipFile(source) as arc:
                records = arc.infolist()
                old = legacy.INDEX in arc.namelist()
                require(
                    0 < len(records) <= 50000 and sum(x.file_size for x in records) <= 16 * 1024**3,
                    "zipsize",
                    "存档包超过 16 GiB 或文件数量过多。",
                )
                seen = set()
                for f in records:
                    require(
                        f.orig_filename == f.filename and "\\" not in f.orig_filename,
                        "zipentry",
                        "压缩包包含无效路径。",
                    )
                    rel = f.filename.rstrip("/")
                    dest = inside(temp, rel)
                    require(
                        rel.casefold() not in seen
                        and not f.flag_bits & 1
                        and ((f.external_attr >> 16) & 0o170000) != 0o120000,
                        "zipentry",
                        "不允许重复、加密或链接文件。",
                    )
                    seen.add(rel.casefold())
                    if f.is_dir():
                        continue
                    accepted = rel == INDEX or rel.startswith("slots/")
                    if old:
                        accepted = rel in {
                            legacy.INDEX,
                            legacy.HEADER,
                            legacy.LISTING,
                            legacy.EDIT_LIST,
                        } or rel.startswith(("containers/", "editable/"))
                    require(accepted, "zipentry", "请选择 Xbox Save Transfer 导出的备份 ZIP。")
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with arc.open(f) as src, dest.open("xb") as out:
                        shutil.copyfileobj(src, out, 1024 * 1024)
            if old:
                return legacy.convert(temp, base, game, library, archive=True)
            imported = load(temp, game, full=True)
            safe = prepare_batch(game, "import")
            safe["slots"] = imported["slots"]
            allowed = {INDEX}
            for slot in safe["slots"].values():
                for n in range(len(slot["files"])):
                    for edit in (False, True):
                        allowed.add(location(temp, slot, n, edit).relative_to(temp).as_posix())
            require(
                all(p.relative_to(temp).as_posix() in allowed for p in temp.rglob("*") if p.is_file()),
                "zipentry",
                "压缩包内有清单之外的文件。",
            )
        except (
            zipfile.BadZipFile,
            EOFError,
            zlib.error,
            NotImplementedError,
            RuntimeError,
            OverflowError,
        ) as e:
            raise Fault("badzip", "备份压缩包已损坏或格式不受支持。") from e
        return seal(temp, base, safe, game, library)
