from __future__ import annotations

import shutil
import uuid

from . import workspace as ws
from .model import Fault, Manifest, file_sha, now, read, require, save, sha, stamp


def prepare(root, game, selection, directory, restore=None):
    baseline = ws.load(root, game, full=True)
    ws.check_names(selection, baseline["slots"])
    source = ws.load(restore, game, full=True) if restore else baseline
    use_draft = not restore or source["kind"] in {"backup", "draft", "import"}
    require(set(selection) <= source["slots"].keys(), "restore_scope", "选中的容器不在该备份内。")
    plan = dict(
        id=stamp(),
        game=game.key,
        batch=baseline["uid"],
        when=now(),
        mode="restore" if restore else "upload",
        changes={},
    )
    for name in selection:
        slot = baseline["slots"][name]
        old = {v["name"]: v["sha"] for v in slot["files"]}
        other = source["slots"][name]
        require(
            {item["name"] for item in other["files"]} == set(old),
            "layout",
            "备份和目标槽的文件结构不同。",
            name,
        )
        changes = []
        for i, item in enumerate(other["files"]):
            origin = ws.location(restore or root, other, i, use_draft)
            digest = file_sha(origin)
            if digest != old[item["name"]]:
                changes.append(
                    {"name": item["name"], "sha": digest, "size": origin.stat().st_size, "ordinal": i}
                )
        if changes:
            require(
                name.lower().endswith(",savedgame") and slot["etag"],
                "protected",
                "没有可用的版本号或类型不支持写入。",
                name,
            )
            plan["changes"][name] = dict(
                label=slot["entry"].get("displayName") or name,
                files=changes,
                version=Manifest(slot["etag"], slot["manifest"]).version,
            )
    require(plan["changes"], "unchanged", "所选存档没有需要发送的更改。")
    directory = directory / plan["id"]
    directory.mkdir(parents=True, exist_ok=False)
    try:
        for name, change in plan["changes"].items():
            for f in change["files"]:
                f["new"] = str(uuid.uuid4())
                path = directory / f["new"]
                shutil.copyfile(
                    ws.location(restore or root, source["slots"][name], f["ordinal"], use_draft), path
                )
                require(file_sha(path) == f["sha"], "editing", "文件仍在改动，请保存完成后重新预览。")
        save(directory / "plan.json", plan)
    except Exception:
        shutil.rmtree(directory, ignore_errors=True)
        raise
    return plan, directory


def summary(plan):
    return {
        "id": plan["id"],
        "mode": plan["mode"],
        "containers": [
            dict(
                name=k,
                label=ch["label"],
                files=[{f: v[f] for f in ("name", "sha", "size")} for v in ch["files"]],
            )
            for k, ch in plan["changes"].items()
        ],
    }


def snapshot(cloud, base, library, entries, names, progress, kind, parent, *, before_seal=None):
    result = ws.prepare_batch(cloud.game, kind, parent)
    with ws.staging(base) as temp:
        for k in names:
            require(k in entries, "removed", "云端已删除某个容器。", k)
            entry = entries[k]
            version = ws.index_version(entry, cloud)
            m, files = ws.read_slot(cloud, entry, version, progress)
            result["slots"][k] = ws.record_slot(temp / "slots" / ws.slot_dir(entry), entry, m, files)
        if before_seal:
            before_seal(temp, result)
        return ws.seal(temp, base, result, cloud.game, library)


def carry_edits(root, b, changes, journal, staged, new):
    for name, slot in b["slots"].items():
        current = new["slots"][name]
        if name in changes:
            require(
                {f["name"]: f["sha"] for f in current["files"]} == journal["items"][name]["target"]["hashes"],
                "mismatch",
                "刷新后存档不同，请检查上传日志。",
            )
            continue
        for i, f in enumerate(slot["files"]):
            draft = ws.location(root, slot, i, True)
            digest = file_sha(draft)
            if digest != f["sha"]:
                require(
                    Manifest(slot["etag"], slot["manifest"]).version
                    == Manifest(current["etag"], current["manifest"]).version
                    and current["files"][i]["name"] == f["name"]
                    and current["files"][i]["sha"] == f["sha"],
                    "draft",
                    "另一个有本地更改的容器已在云端更新，请打开原批次检查。",
                )
                copy = ws.location(staged, current, i, True)
                shutil.copyfile(draft, copy)
                require(
                    file_sha(copy) == digest == file_sha(draft),
                    "editing",
                    "文件仍在改动，请保存完成后重新预览。",
                )


def verify_remote(cloud, name, expected):
    m = cloud.manifest(name)
    require(m.refs == expected["refs"], "references", "云端文件引用与计划不一致，请只读核对。", name)
    for p in m.parts:
        data = cloud.content(p)
        require(
            sha(data) == expected["hashes"].get(p.name),
            "verify",
            "云端回读与本地文件不一致。",
            name + " · " + p.name,
        )
    require(m.version == cloud.manifest(name).version, "concurrent", "回读期间云端出现新的修改。", name)


def reconcile(cloud, record):
    journal = read(record)
    require(journal["game"] == cloud.game.key, "account", "该上传记录属于另一个账号或游戏。")
    outcomes = {}
    for k, row in journal["items"].items():
        if row["state"] == "pending":
            outcomes[k] = "未提交"
            continue
        m = cloud.manifest(k)
        if m.refs == row["target"]["refs"]:
            verify_remote(cloud, k, row["target"])
            outcomes[k] = "已核实"
        elif m.version == row["old"]:
            outcomes[k] = "未写入"
        else:
            outcomes[k] = "版本不同"
    journal["check"] = outcomes
    journal["checked"] = now()
    save(record, journal)
    return outcomes


def execute(cloud, base, library, root, plan, directory, progress=lambda s: None):
    g = cloud.game
    require(
        plan["game"] == g.key and read(directory / "plan.json") == plan,
        "plan",
        "预览内容发生变化，请重新预览。",
    )
    b = ws.load(root, g, full=True)
    changes = plan["changes"]
    require(
        b["uid"] == plan["batch"] and set(changes) <= set(b["slots"]),
        "batch",
        "已切换到其他批次，请重新预览。",
    )
    ids = {
        part.ref for slot in b["slots"].values() for part in Manifest(slot["etag"], slot["manifest"]).parts
    }
    journal = {
        "game": g.key,
        "batch": b["uid"],
        "id": plan["id"],
        "mode": plan["mode"],
        "status": "preparing",
        "items": {},
    }
    for name, ch in changes.items():
        slot = b["slots"][name]
        original = Manifest(slot["etag"], slot["manifest"])
        require(ch["version"] == original.version, "version", "当前备份的版本号已经改变。", name)
        hashes = {f["name"]: f["sha"] for f in slot["files"]}
        newrefs = original.refs.copy()
        for f in ch["files"]:
            new = f["new"]
            src = directory / new
            require(
                str(uuid.UUID(new)) == new
                and new not in ids
                and src.stat().st_size == f["size"]
                and file_sha(src) == f["sha"],
                "tamper",
                "待发送文件已变化。",
                f["name"],
            )
            require(f["name"] in hashes, "file", "目标容器不存在该文件。")
            hashes[f["name"]] = f["sha"]
            newrefs[f["name"]] = new
            ids.add(new)
        if plan["mode"] == "upload":
            for n, f in enumerate(slot["files"]):
                require(
                    file_sha(ws.location(root, slot, n, True)) == hashes[f["name"]],
                    "editing",
                    "预览以后本地文件发生变化，请重新预览。",
                    name + " · " + f["name"],
                )
        journal["items"][name] = {
            "state": "pending",
            "old": original.version,
            "target": {"refs": newrefs, "hashes": hashes},
        }
    record = directory / "journal.json"
    require(not record.exists(), "spent", "本次计划已执行过，请先只读核对。")

    def checkpoint(status):
        journal.update(status=status, updated=now())
        save(record, journal)

    checkpoint("preflight")
    library.put("last:" + g.key, str(record))
    locked = False
    attempted = False
    try:
        progress("检查本地副本")
        if plan["mode"] == "restore":
            saved = ws.duplicate(root, base, g, library, "draft")
            journal["savedDraft"] = saved.name
        progress("正在申请云端写入锁")
        cloud.acquire()
        locked = True
        entries = cloud.entries()
        for k, row in journal["items"].items():
            require(
                k in entries and ws.current(cloud, k, entries[k]).version == row["old"],
                "conflict",
                "云端存档已经更新，未覆盖新进度。请重新下载并核对。",
                k,
            )
        progress("正在备份即将写入的容器")
        previous = snapshot(cloud, base, library, entries, changes, progress, "before", b["uid"])
        journal["before"] = previous.name
        before = ws.load(previous, g, full=True)
        for k in changes:
            pre = before["slots"][k]
            require(
                Manifest(pre["etag"], pre["manifest"]).version == journal["items"][k]["old"]
                and {f["name"]: f["sha"] for f in pre["files"]}
                == {f["name"]: f["sha"] for f in b["slots"][k]["files"]},
                "conflict",
                "上传前回读与下载时不一致。",
                k,
            )
        checkpoint("locked")
        for ordinal, (k, ch) in enumerate(changes.items(), 1):
            old = before["slots"][k]
            item = journal["items"][k]
            require(
                ws.current(cloud, k, entries[k]).version == item["old"],
                "conflict",
                "云端版本已改变，已停止。",
                k,
            )
            for f in ch["files"]:
                label = f"{ordinal}/{len(changes)} · {k} · {f['name']}"
                progress(label)
                p = directory / f["new"]
                require(file_sha(p) == f["sha"], "tamper", "发送内容与预览不同，已停止。", label)
                try:
                    cloud.upload(
                        f["new"],
                        p,
                        lambda done, total, caption=label: progress(
                            caption + f" · {done * 100 // max(1, total)}%"
                        ),
                        expected=f["sha"],
                    )
                except Fault as e:
                    raise e.at(label) from e
            require(
                ws.current(cloud, k, entries[k]).version == item["old"],
                "conflict",
                "提交前云端发生变化，已停止。",
                k,
            )
            item["state"] = "submitting"
            checkpoint("writing")
            attempted = True
            cloud.publish(entries[k], item["target"]["refs"], old["etag"])
            item["state"] = "submitted"
            checkpoint("verifying")
            progress("回读校验 · " + k)
            verify_remote(cloud, k, item["target"])
            item["state"] = "verified"
            checkpoint("verifying")
        checkpoint("verified")
        try:
            progress("更新本次下载")
            after = snapshot(
                cloud,
                base,
                library,
                cloud.entries(),
                b["slots"],
                progress,
                "restored" if plan["mode"] == "restore" else "readback",
                b["uid"],
                before_seal=lambda staged, new: carry_edits(root, b, changes, journal, staged, new),
            )
            journal["after"] = after.name
        except Exception as e:
            journal["refreshIssue"] = str(e) if isinstance(e, Fault) else type(e).__name__
        checkpoint("verified")
    except BaseException as e:
        journal["error"] = e.code if isinstance(e, Fault) else type(e).__name__
        checkpoint("uncertain" if attempted else "not-written")
        if attempted:
            statuses = {
                "pending": "未提交",
                "submitting": "提交中断",
                "submitted": "待核对",
                "verified": "已核实",
            }
            detail = [k + " · " + statuses[v["state"]] for k, v in journal["items"].items()]
            context = str(e) + "\n" + e.detail if isinstance(e, Fault) else type(e).__name__
            raise Fault(
                "uncertain",
                "写入已开始，结果尚未全部核实。请先执行只读核对，勿直接重试。",
                context + "\n" + "\n".join(detail[:20]),
            ) from e
        raise
    finally:
        if locked:
            try:
                cloud.release(attempted)
            except Exception as error:
                journal["unlockIssue"] = error.code if isinstance(error, Fault) else type(error).__name__
                save(record, journal)
    return journal
