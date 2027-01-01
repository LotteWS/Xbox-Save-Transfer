from __future__ import annotations

import re
import stat
import uuid
from pathlib import Path

from .cloud import container_path
from .model import file_sha, require


def file_label(name):
    require(
        isinstance(name, str) and name.strip() == name and 0 < len(name) <= 65
        and name not in (".", "..") and not re.search(r"[\x00-\x1f\\/:*?\"<>|]", name),
        "filename", "请输入有效的文件名，最多 65 个字符。", str(name),
    )
    return name


def plain(path):
    info = path.lstat()
    require(not path.is_symlink() and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "link", "请移除文件夹中的链接或联接点。", str(path))
    return info


def selected_file(path, root):
    info = plain(path)
    require(stat.S_ISREG(info.st_mode) and path.resolve().is_relative_to(root),
            "source", "请选择本地文件。", str(path))
    return dict(path=path, size=info.st_size, digest=file_sha(path))


def validate_file(item, root):
    path = item["path"]
    plain(path)
    require(path.is_file() and path.resolve().is_relative_to(root) and file_sha(path) == item["digest"],
            "changed", "本地文件已变化，请重新选择。", path.name)


def collect(path, mode, report):
    path = Path(path).resolve()
    report("正在读取本地文件")
    groups = {}
    skipped = 0
    if mode == "file":
        root = path.parent
        groups[""] = [selected_file(path, root)]
    else:
        require(path.is_dir(), "folder", "请选择文件夹。")
        root = path

        def walk(folder):
            nonlocal skipped
            files, children = [], []
            for p in sorted(folder.iterdir(), key=lambda item: item.name.casefold()):
                info = plain(p)
                if stat.S_ISDIR(info.st_mode):
                    children.append(p)
                elif (folder == root and mode == "parent") or p.name.casefold() in ("desktop.ini", "thumbs.db"):
                    skipped += 1
                else:
                    file_label(p.name)
                    files.append(selected_file(p, root))
            if files:
                relative = "" if folder == root else folder.relative_to(root).as_posix()
                groups[relative] = files
            for child in children:
                walk(child)

        walk(path)
    require(groups, "empty", "没有找到可上传的文件。请选择包含存档文件的文件夹。")
    record = dict(token=uuid.uuid4().hex, mode=mode, root=root, groups=groups)
    return record, dict(
        token=record["token"], mode=mode, name=path.name, path=str(path),
        count=sum(map(len, groups.values())), skipped=skipped,
    )


def destinations(record, base, filename):
    mode = record["mode"]
    if mode != "parent":
        require(isinstance(base, str) and base, "container", "请填写有效的容器名称。")
        if base.lower().endswith(",savedgame"):
            base = base.rsplit(",", 1)[0]
        container_path(base)
    result, folded = {}, set()
    for relative, files in record["groups"].items():
        label = relative if mode == "parent" else base + ("/" + relative if relative else "")
        container_path(label)
        require(label.casefold() not in folded, "duplicate", "存在重名容器，请检查文件夹名称。", label)
        folded.add(label.casefold())
        items = {}
        for item in files:
            name = file_label(filename if mode == "file" else item["path"].name)
            require(name not in items, "duplicate", "容器中存在重名文件。", name)
            items[name] = item
        result[label] = items
    return result
