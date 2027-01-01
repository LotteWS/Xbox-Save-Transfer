from __future__ import annotations

import re
import time

from . import __version__
from .gateway import architecture, scrub
from .model import now

OPERATIONS = {
    "updateDownload": "下载更新",
    "updateVisit": "前往发布页面",
    "labList": "读取实验性选项",
    "labToggle": "实验性功能设置",
    "labPick": "选择本地文件",
    "labDirectory": "查看存档目录结构",
    "labPreview": "预览上传",
    "labDo": "实验性操作",
    "clientError": "界面操作",
    "connect": "读取账号与游戏库",
    "profile": "验证 Xbox 账号",
    "metadata": "添加游戏信息",
    "root": "更改存档目录",
    "drive": "切换存档磁盘",
    "scan": "刷新云存档",
    "download": "下载所选存档",
    "backup": "创建备份",
    "import": "导入 ZIP",
    "importFolder": "导入备份目录",
    "export": "导出 ZIP",
    "edit": "保存编辑",
    "replace": "替换文件",
    "reset": "还原本地文件",
    "send": "发送存档",
    "check": "只读核对",
    "tag": "更改游戏标记",
    "preview": "生成发送预览",
    "artMiss": "获取游戏图片",
    "countReport": "查询云存档数量",
    "open": "打开目录",
    "copyNotice": "复制诊断信息",
    "read": "读取文件",
    "preferences": "保存设置",
    "select": "打开游戏",
    "view": "打开批次",
    "place": "放入文件",
    "chooseSource": "选择来源",
    "localRead": "读取本机文件",
    "localSave": "另存为本机文件",
    "preparePlace": "检查替换文件",
    "restoreTargets": "读取备份",
    "editDirectory": "打开编辑目录",
    "languageTemplate": "打开语言模板",
    "languageDirectory": "打开语言目录",
}
PICKERS = {
    "root",
    "metadata",
    "drive",
    "import",
    "importFolder",
    "export",
    "replace",
    "localSave",
    "chooseSource",
}
GAME_OPERATIONS = {
    "labList", "labPick", "labDo", "labPreview", "labDirectory",
    "scan",
    "download",
    "view",
    "backup",
    "export",
    "import",
    "importFolder",
    "edit",
    "reset",
    "read",
    "send",
    "preview",
    "check",
    "replace",
    "preparePlace",
    "place",
    "restoreTargets",
    "editDirectory",
}


def redacted(s, service):
    msg = scrub(s)
    if service.user and len(service.user) > 5:
        msg = msg.replace(service.user, "<账号>")
    msg = re.sub(r"(?i)\b(xuid|token|cookie|authorization|signature|sig)\s*[:=]\s*[^\s,]+", r"\1=<隐藏>", msg)
    msg = re.sub(r"(?i)\b[A-Z]:[\\/][^\r\n]*", "<本地路径>", msg)
    msg = re.sub(r"\\\\[^\\\s]+\\[^\r\n]+", "<本地路径>", msg)
    return scrub(msg)


def notify(service, op, args, result, stage, started):
    status = "success"
    error = result.get("error") or {}
    val = result.get("value")
    scope = service.selected if op in GAME_OPERATIONS else ""
    if op in {"tag", "select"} and args.get("key") in service.games:
        scope = args["key"]
    if op == "open" and args.get("kind") != "root":
        scope = service.selected
    if op == "metadata" and not error and val:
        scope = service.selected
    if op == "chooseSource" and args.get("kind") == "batch":
        scope = service.selected
    g = service.games.get(scope)
    name = OPERATIONS.get(op, op)
    title = name + "完成"
    detail = ""
    text = ""
    if error:
        status = "warning" if error.get("code") == "uncertain" else "error"
        title = name + ("待核对" if status == "warning" else "失败")
        text = error.get("message", "未完成。")
        detail = error.get("detail", "")
    elif op == "updateDownload":
        if not val:
            return None
        title = "更新包已下载"
        text = val
    elif op == "updateVisit":
        return None
    elif op == "labDo":
        title = val["title"]
        text = " · ".join(val["names"])
        detail = val.get("path") or ""
    elif op in ("labList", "labPick", "labToggle", "labPreview", "labDirectory"):
        return None
    elif op in PICKERS and val is False:
        return None
    elif op == "countReport":
        if not val:
            return None
        status = "warning"
        title = "部分游戏未能查询云存档数量"
        text = f"{len(val)} 款游戏查询失败，未计为无存档。"
        detail = "\n".join(val)
    elif op == "artMiss":
        if not val:
            return None
        status = "warning"
        title = "部分游戏图片不可用"
        text = f"{len(val)} 款游戏未能取得匹配图片，已显示名称占位。可刷新游戏库重试。"
        detail = "\n".join(val)
    elif op == "languageTemplate":
        text = "请编辑并保存模板，重启后即可选择新语言。"
    elif op in (
        "open",
        "copyNotice",
        "read",
        "select",
        "view",
        "preferences",
        "localRead",
        "preparePlace",
        "restoreTargets",
        "editDirectory",
        "languageDirectory",
    ):
        return None
    elif op == "chooseSource":
        text = f"识别出 {len(val)} 个本地文件。"
    elif op == "place":
        text = f"{val['container']} · {val['name']}，已替换本地副本，尚未发送。"
    elif op == "localSave":
        text = "已写入独立文件，未修改来源。"
    elif op == "profile":
        if args.get("startup"):
            return None
        text = "Xbox 已连接"
    elif op == "connect":
        games = list(service.games.values())
        text = (
            f"本次读取 {service.last_seen} 款游戏。"
            + f"库中共 {len(games)} 款游戏，{sum(g.ready for g in games)} 款具有完整存储标识。"
        )
    elif op == "metadata" and g:
        text = f"Title ID {g.title} · {g.pfn}"
    elif op == "scan":
        text = f"列出 {len(service.session.slots)} 个容器。"
        bad = [row for row in service.session.slots if row.get("error")]
        if bad:
            status = "warning"
            title = "部分存档未能读取"
            text += f"其中 {len(bad)} 个暂不可用。"
            detail = "\n".join(row["id"] + " · " + row["error"] for row in bad[:8])
    elif op == "download":
        text = f"本次请求 {len(args['names'])} 个，当前批次共 {next(r['count'] for r in service.lib.batches(g) if r['uid'] == service.session.current)} 个容器。"
        detail = "、".join(args["names"][:16])
    elif op == "preview":
        title = "发送预览已就绪" if val["mode"] == "upload" else "恢复预览已就绪"
        text = f"涉及 {len(val['containers'])} 个容器，尚未写入云端。"
    elif op == "send":
        title = "恢复已回读验证" if val.get("restored") else "上传已回读验证"
        text = f"已验证 {len(val['written'])} 个容器。"
        detail = "、".join(val["written"][:16])
        if val["warnings"]:
            status = "warning"
            text += " ".join(val["warnings"])
    elif op == "check":
        text = " · ".join(k + " " + v for k, v in val.items())
        if any(v != "已核实" for v in val.values()):
            status = "warning"
    elif op in ("replace", "reset", "edit"):
        text = f"{args.get('container', '')} · {args.get('name', '')}，仅更改了本地副本。"
    elif op == "backup":
        text = f"已建立独立副本 {val}。"
    elif op == "root" or op == "drive":
        text = "新备份将写入所选目录，原有备份仍可打开。"
    elif op in ("import", "importFolder", "export"):
        text = "文件校验通过。"
    elif op == "tag":
        text = (
            ("已加入待办清单" if args["value"] else "已移出待办清单")
            if args["flag"] == "favorite"
            else ("已隐藏" if args["value"] else "已取消隐藏")
        )
    context = (g.name + " · ") if g else ""
    diagnostic = "\n".join(
        filter(
            None,
            [
                f"Xbox Save Transfer {__version__} · Windows {architecture()} · {service.env}",
                f"{now()} · {op} · {status} · {time.monotonic() - started:.2f} s",
                f"Title ID {g.title} · " + redacted(g.name, service) if g else "",
                title,
                redacted(text, service),
                redacted(stage, service) if stage else "",
                str(error.get("code", "")),
                redacted(detail, service) if detail else "",
            ],
        )
    )
    mid = service.lib.notify(service.env, service.user, scope, op, status, title, context + text, diagnostic)
    return {"seq": mid, "title": title, "body": context + text, "status": status}
