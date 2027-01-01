from __future__ import annotations

import re
import uuid
from contextlib import closing, contextmanager

from . import recovery, upload_sources, workspace as ws
from .cloud import container_path
from .languages import CONFIRM, FINAL, RISK
from .model import Fault, now, require, sha

FEATURES = ("master", "remove", "create", "drop", "file", "outside")
TITLES = {
    "remove": "已删除选中的云存档",
    "clear": "已清空此游戏的云存档",
    "drop": "已删除选中的容器",
    "create": "已创建容器",
    "file": "文件已上传到指定容器",
    "outside": "文件已上传到容器外",
    "undo": "已撤销上次删除",
}


def flags(service):
    stored = service.lib.get("experiments", {})
    enabled = service.languages.can_confirm() and stored.get("master") is True
    return {**{k: enabled and stored.get(k) is True for k in FEATURES}, "undo": enabled}


def toggle(service, key, enabled, phrase):
    require(key in FEATURES and type(enabled) is bool, "option", "请选择可用的实验性功能。")
    state = flags(service)
    require(key == "master" or state["master"], "master", "请先开启实验性功能总开关。")
    if enabled:
        require(service.languages.can_confirm(), "language", "请在当前语言文件中补译风险声明、“我确定”、“我”和各项确认句，然后保存并重启应用。")
        prompt = RISK if key == "master" else CONFIRM
        require(phrase == service.languages.current["strings"].get(prompt, prompt), "confirmation", "输入的文字与提示不一致。")
    if key == "master" and not enabled:
        state = {}
    state[key] = enabled
    service.lib.put("experiments", {k: bool(state.get(k)) for k in FEATURES})
    service.experiment = None
    return True


def require_feature(service, key):
    name = "remove" if key == "clear" else key
    state = flags(service)
    require(state["master"] and state.get(name), "option", "请先在设置中开启对应的实验性功能。")
    require(service.verified and service.game.ready, "profile", "请先验证 Xbox 账号。")


def base_name(key):
    require(key.lower().endswith(",savedgame"), "type", "请选择存档容器。", key)
    base = key.rsplit(",", 1)[0]
    container_path(base)
    return base


def find_container(rows, base):
    matches = [key for key in rows if key.casefold() == (base + ",savedgame").casefold()]
    require(len(matches) <= 1, "conflict", "存在多个同名容器，请核对名称。")
    return matches[0] if matches else None


def checked_version(row):
    value = row.get("etag")
    require(value and value != "*", "version", "请刷新后重新选择存档。")
    return value


def inventory(c):
    return c.entries(display=True)


def update_view(service, rows, absent):
    current = service.session
    current.slots = [ws.info(item, service.game) for item in rows.values()]
    current.versions = {k: "etag:" + e["etag"] for k, e in rows.items() if e.get("etag")}
    current.fetched = now()
    current.token = uuid.uuid4().hex if len(current.versions) == len(rows) else ""
    service.count_request = ""
    service.lib.count_saves(service.game, None if absent else len(rows), "no_data" if absent else "")


def begin(service):
    require_feature(service, "master")
    service.experiment = None
    service.report("正在读取云存档列表")
    with closing(service._cloud()) as c:
        rows = inventory(c)
        absent = c.storage_absent
    with recovery.recovery_store(service.data) as db:
        undo = recovery.latest(db, service.game)
    token = uuid.uuid4().hex
    service.experiment = dict(game=service.game.key, token=token, rows=rows, undo=undo)
    service.lib.count_saves(service.game, None if absent else len(rows), "no_data" if absent else "")
    return dict(
        token=token, path="/" + str(uuid.uuid4()).upper() + ",binary", undo=undo,
        slots=[dict(ws.info(row, service.game), base=key.rsplit(",", 1)[0]) for key, row in rows.items()],
    )


def active(service, data):
    key = data.get("key")
    require(key in TITLES, "option", "请选择可用的实验性功能。")
    require_feature(service, key)
    state = service.experiment
    require(
        state and state["game"] == service.game.key and data.get("token") == state["token"],
        "expired", "请重新打开实验性选项。",
    )
    return state


def pick(service, data, picker):
    state = active(service, data)
    mode = data.get("mode", "file")
    require((data["key"] == "file" and mode in ("parent", "folder", "file")) or
            (data["key"] == "outside" and mode == "file"), "option", "请选择文件上传方式。")
    path = picker("file" if mode == "file" else "folder")
    if not path:
        return False
    selection, info = upload_sources.collect(path, mode, service.report)
    state["file"] = dict(selection, key=data["key"])
    state.pop("plan", None)
    return info


def selected_source(state, data):
    selected = state.get("file")
    require(selected and data.get("file") == selected["token"] and data["key"] == selected["key"],
            "file", "请重新选择本地文件。")
    return selected


def preview(service, data):
    state = active(service, data)
    require(data["key"] == "file", "option", "请选择文件上传方式。")
    selected = selected_source(state, data)
    groups = upload_sources.destinations(selected, data.get("container"), data.get("filename"))
    state.pop("plan", None)
    service.report("正在核对上传位置")
    rows = state["rows"]
    targets, public = [], []
    with closing(service._cloud()) as cloud:
        current = inventory(cloud)
        for base, items in groups.items():
            key = find_container(rows, base)
            require(find_container(current, base) == key, "conflict", "存档列表已变化，请重新确认上传位置。", base)
            refs, label, version = {}, "", ""
            if key:
                entry = check_entry(rows, current, key)
                m = ws.current(cloud, key, entry)
                require(m.etag == checked_version(entry), "conflict", "请刷新后重新选择存档。")
                refs, label, version = m.refs, entry.get("displayName"), m.etag
                base = base_name(key)
            public.append(dict(base=base, create=not key, files=[
                dict(name=n, size=item["size"], replace=n in refs, source=item["path"].name)
                for n, item in items.items()
            ]))
            targets.append(dict(base=base, key=key, refs=refs, display=label, version=version, files=items))
    state["plan"] = dict(id=uuid.uuid4().hex, targets=targets)
    return dict(id=state["plan"]["id"], targets=public)


@contextmanager
def write_session(cloud):
    cloud.acquire()
    attempt = {"changed": False}
    try:
        yield attempt
    finally:
        cloud.release(attempt["changed"])


def check_entry(before, rows, key):
    require(key in before and key in rows and checked_version(before[key]) == checked_version(rows[key]),
            "conflict", "请刷新后重新选择存档。", key)
    return rows[key]


def delete(service, db, cloud, attempt, before, rows, data):
    clear = data["key"] == "clear"
    if clear:
        require(set(before) == set(rows), "conflict", "存档列表已变化，请重新确认清空范围。")
    keys = list(before) if clear else data.get("names")
    require(isinstance(keys, list) and keys and all(isinstance(k, str) for k in keys) and len(set(keys)) == len(keys),
            "selection", "请至少选择一个存档容器。")
    for key in keys:
        base_name(key)
        check_entry(before, rows, key)
    batch = recovery.snapshot(db, cloud, rows, keys, service.report)
    service.report("正在删除云存档")
    for key in keys:
        current = check_entry(before, inventory(cloud), key)
        version = checked_version(current)
        original, manifest = recovery.saved_container(db, batch, key)
        require(original["etag"] == version and ws.current(cloud, key, current).version == manifest.version,
                "conflict", "请刷新后重新选择存档。", key)
        recovery.mark_attempt(db, batch, key)
        attempt["changed"] = True
        cloud.remove_container(base_name(key), version)
    return keys


def undo(service, db, cloud, attempt, state, rows):
    record = recovery.latest(db, service.game)
    require(record and record == state["undo"], "undo", "删除记录已变化，请重新打开实验性选项。")
    batch, keys = record["id"], record["names"]
    service.report("正在恢复删除副本")
    for key in keys:
        found = find_container(rows, base_name(key))
        if found:
            require(found == key, "conflict", "同名容器已有其他内容，已保留云端存档。", key)
            recovery.verify_contents(db, batch, cloud, key, rows[key])
    for key in keys:
        if key in rows:
            continue
        entry, refs = recovery.restore_files(db, batch, key, cloud)
        base = base_name(key)
        require(not find_container(inventory(cloud), base), "conflict", "请刷新后重新选择存档。", key)
        attempt["changed"] = True
        cloud.store_container(base, refs, file_time=entry.get("clientFileTime"), display=entry.get("displayName"))
    return keys


def push(service, cloud, ident, path, digest):
    service.report("正在上传本地文件")
    cloud.upload(ident, path, lambda done, total: service.report(f"{path.name} · {done}/{total}"), expected=digest)
    content = cloud.read_object(ident)
    require(content is not None and sha(content) == digest, "verify", "云端回读与本地文件不一致。", path.name)


def outside(service, cloud, state, data):
    selected = selected_source(state, data)
    item = selected["groups"][""][0]
    upload_sources.validate_file(item, selected["root"])
    path, digest = item["path"], item["digest"]
    target = data.get("target", "").strip()
    match = re.fullmatch(r"/?([a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12})(?:,binary)?", target, re.I)
    require(match and uuid.UUID(match[1]).int, "target", "请输入有效的 UUID 文件标识。")
    ident = str(uuid.UUID(match[1]))
    require(cloud.read_object(ident) is None, "occupied", "该文件标识已被使用，请换一个标识。")
    address = "/" + ident.upper() + ",binary"
    handle = "outside:" + service.game.key + ":" + ident
    service.lib.put(handle, dict(name=path.name, path=address, time=now(), status="pending"))
    push(service, cloud, ident, path, digest)
    service.lib.put(handle, dict(name=path.name, path=address, time=now(), status="verified"))
    return [path.name, address], address


def create(cloud, attempt, state, rows, data):
    base = data.get("container", "")
    if base.lower().endswith(",savedgame"):
        base = base.rsplit(",", 1)[0]
    container_path(base)
    require(not find_container(rows, base) and not find_container(state["rows"], base),
            "exists", "容器已存在，请换一个名称。")
    attempt["changed"] = True
    cloud.store_container(base, {})
    return {base: {}}


def check_destination(cloud, state, rows, item):
    base, key = item["base"], item["key"]
    require(find_container(rows, base) == key, "conflict", "存档列表已变化，请重新确认上传位置。", base)
    if key:
        entry = check_entry(state["rows"], rows, key)
        current = ws.current(cloud, key, entry)
        require(current.etag == item["version"] and current.refs == item["refs"],
                "conflict", "请刷新后重新选择存档。", key)


def send_groups(service, cloud, attempt, state, data, rows):
    selected = selected_source(state, data)
    plan = state.get("plan")
    require(plan and plan["id"] == data.get("plan"), "plan", "请重新预览上传位置。")
    targets = plan["targets"]
    for item in targets:
        check_destination(cloud, state, rows, item)
        for f in item["files"].values():
            upload_sources.validate_file(f, selected["root"])
    completed = {}
    for ordinal, item in enumerate(targets, 1):
        refs = item["refs"].copy()
        base = item["base"]
        try:
            for name, file in item["files"].items():
                ident = str(uuid.uuid4())
                push(service, cloud, ident, file["path"], file["digest"])
                refs[name] = ident
            service.report(f"{ordinal}/{len(targets)} · {base}")
            check_destination(cloud, state, inventory(cloud), item)
            attempt["changed"] = True
            cloud.store_container(base, refs, version=item["version"], display=item["display"])
            current = inventory(cloud)
            key = find_container(current, base)
            require(key and ws.current(cloud, key, current[key]).refs == refs,
                    "uncertain", "请刷新并核对容器内容。", base)
            completed[base] = refs
        except (Fault, OSError) as exc:
            if completed:
                raise Fault("partial", "部分容器已上传。请查看完成清单并核对中断位置。",
                            "\n".join([*completed, "→ " + base, str(exc)])) from exc
            raise
    return completed


def require_confirmation(service, data, key):
    require(data.get("confirmed") is True, "confirm", "请先确认操作。")
    phrase = service.languages.current["strings"].get(FINAL[key], FINAL[key])
    require(data.get("phrase") == phrase, "confirmation", "输入的文字与提示不一致。")


def execute(service, data):
    state = active(service, data)
    key = data["key"]
    require_confirmation(service, data, key)
    service.experiment = None
    service.cancel_preview()
    service.count_request = ""
    service.session.token = ""
    service.session.versions.clear()
    service.session.fetched = ""
    service.session.slots = []
    address = ""
    with closing(service._cloud()) as cloud, recovery.recovery_store(service.data) as db:
        with write_session(cloud) as attempt:
            rows = inventory(cloud)
            if key in ("remove", "clear", "drop"):
                names = delete(service, db, cloud, attempt, state["rows"], rows, data)
            elif key == "undo":
                names = undo(service, db, cloud, attempt, state, rows)
            elif key == "outside":
                names, address = outside(service, cloud, state, data)
            else:
                targets = create(cloud, attempt, state, rows, data) if key == "create" else send_groups(
                    service, cloud, attempt, state, data, rows
                )
        service.report("正在回读云存档")
        after = inventory(cloud)
        update_view(service, after, cloud.storage_absent)
        if key in ("remove", "clear", "drop"):
            require(not any(k in after for k in names) and (key != "clear" or not after),
                    "uncertain", "删除结果与预期不符，请刷新云存档。")
        elif key == "undo":
            batch = state["undo"]["id"]
            for name in names:
                require(name in after, "uncertain", "恢复后未找到容器，删除副本已保留。", name)
                recovery.verify_contents(db, batch, cloud, name, after[name])
            recovery.discard(db, batch, service.game)
        elif key != "outside":
            names = []
            for base, refs in targets.items():
                name = find_container(after, base)
                require(name and ws.current(cloud, name, after[name]).refs == refs,
                        "uncertain", "请刷新并核对容器内容。", base)
                names.append(name)
    service.lib.event(service.game, TITLES[key])
    return dict(title=TITLES[key], names=names, path=address)


def directory(service, data):
    available = flags(service)
    require(available["file"] or available["outside"], "option", "请先在设置中开启对应的实验性功能。")
    active(service, {**data, "key": "file" if available["file"] else "outside"})
    require_confirmation(service, data, "structure")
    service.report("正在读取存档目录结构")
    result = []
    with closing(service._cloud()) as cloud:
        entries = inventory(cloud)
        for key, entry in sorted(entries.items()):
            m = ws.current(cloud, key, entry)
            files = [dict(name=p.name, size=p.size) for p in m.parts]
            result.append(dict(name=base_name(key), size=entry.get("size"), files=files))
    return result
