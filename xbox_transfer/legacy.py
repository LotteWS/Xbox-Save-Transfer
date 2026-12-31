from __future__ import annotations

import shutil
from pathlib import Path

from . import workspace as ws
from .model import Fault, Game, Manifest, encode, file_sha, inside, read, require, sha

INDEX = "backup.json"
EDIT_LIST = "workspace.json"
HEADER = "title_metadata.json"
LISTING = "container-index.json"


def validate(condition):
    require(condition, "legacy", "旧版备份的文件、清单或校验值不一致。")


def unique(records, key):
    validate(isinstance(records, list))
    items = {}
    for item in records:
        name = key(item)
        validate(isinstance(name, str) and name and name not in items)
        items[name] = item
    return items


def compatible(root, game, data):
    validate(data.get("schema") == 1 and data.get("complete") is True)
    old = data["target"]
    scope = Game.titlehub(old, old["xuid"], game.env)
    require(
        scope.scope == game.scope
        and data.get("environment") == {"xbox": "microsoft-live", "demo": "mock"}[game.env],
        "scope",
        "备份与当前的账号、游戏或存储环境不一致。",
    )
    validate(isinstance(data["files"], dict) and {HEADER, LISTING} <= data["files"].keys())
    for rel, meta in data["files"].items():
        p = inside(root, rel)
        validate(p.is_file() and p.stat().st_size == meta["size"] and file_sha(p) == meta["sha256"])
    validate(read(inside(root, HEADER)) == old)


def draft_map(root, backup, entries):
    path = inside(root, EDIT_LIST)
    if not path.is_file():
        return {}
    data = read(path)
    validate(data["schema"] == 1 and data["target"] == backup["target"])
    validate(data["backup_sha256"] == file_sha(inside(root, INDEX)))
    edits = unique(data["containers"], lambda row: row["name"])
    validate(edits.keys() == entries.keys())
    seen = set()
    mapping = {}
    for container, edit in edits.items():
        files = unique(edit["files"], lambda row: row["name"])
        validate(files.keys() == {a["name"] for a in entries[container]["atoms"]})
        for name, record in files.items():
            rel = record["path"]
            p = inside(root, rel)
            validate(rel.startswith("editable/") and p.is_file() and p not in seen)
            mapping[container, name] = p
            seen.add(p)
    return mapping


def copy_slot(root, batch, destination, name, record, inventory, edits, used):
    source = record["manifest_path"]
    validate(source.startswith("containers/") and source in inventory and source not in used)
    used.add(source)
    m = Manifest(record.get("etag") or "", read(inside(root, source)))
    index = unique(record["atoms"], lambda a: a["name"])
    pairs = sorted((k, row["atom"]) for k, row in index.items())
    validate(sha(encode(pairs)) == record["manifest_fingerprint"])
    obj = m.raw.get("atoms", m.raw.get("Atoms"))
    actual = (
        obj
        if isinstance(obj, dict)
        else {a.get("name", a.get("Name")): a.get("atom", a.get("Atom")) for a in obj}
    )
    validate(dict(pairs) == actual)
    entry = record["container"]
    validate(m.parts and len(m.parts) == len(index))

    def contents():
        for part in m.parts:
            row = index[part.name]
            rel = row["path"]
            validate(rel not in used and rel.startswith("containers/"))
            used.add(rel)
            validate(inventory[rel] == {"size": row["size"], "sha256": row["sha256"]})
            validate(part.size is None or part.size == row["size"])
            raw = inside(root, rel).read_bytes()
            validate(sha(raw) == row["sha256"])
            yield part.name, raw

    stored = ws.record_slot(destination / "slots" / ws.slot_dir(entry), entry, m, contents())
    batch["slots"][name] = stored
    for i, file in enumerate(stored["files"]):
        old = edits.get((name, file["name"]))
        if old:
            new = ws.location(destination, stored, i, True)
            digest = file_sha(old)
            shutil.copyfile(old, new)
            validate(file_sha(new) == digest == file_sha(old))


def convert(root: Path, base, game, library, *, archive=False):
    try:
        origin = inside(root, INDEX)
        identity = file_sha(origin)
        backup = read(origin)
        compatible(root, game, backup)
        entries = unique(backup["containers"], lambda x: x["container"]["fileName"])
        validate(entries)
        editable = draft_map(root, backup, entries)
        batch = ws.prepare_batch(game, "import")
        used = {HEADER, LISTING}
        with ws.staging(base) as dest:
            for name, record in entries.items():
                copy_slot(root, batch, dest, name, record, backup["files"], editable, used)
            validate(used == backup["files"].keys() and file_sha(origin) == identity)
            if archive:
                permitted = (
                    used | {INDEX, EDIT_LIST} | {p.relative_to(root).as_posix() for p in editable.values()}
                )
                validate(
                    all(p.relative_to(root).as_posix() in permitted for p in root.rglob("*") if p.is_file())
                )
            return ws.seal(dest, base, batch, game, library)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, FileNotFoundError) as exc:
        raise Fault("legacy", "旧版备份的文件、清单或校验值不一致。") from exc
