import zipfile

import pytest

from tests.storage import Service
from xbox_transfer import local
from xbox_transfer import workspace as ws
from xbox_transfer.model import Fault, encode, file_sha, read, save, sha

KEY = "Manual / 测试,savedGame"
ATOM1 = "40c94a1e-7603-4ace-bbfc-5b38189a3f31,binary"
ATOM2 = "340137b2-3e02-49fa-8b14-9f38eb85342e"


def classic(root, g):
    root.mkdir()
    target = g.target()
    original = root / "containers/0000"
    (original / "atoms").mkdir(parents=True)
    (root / "editable").mkdir()
    save(root / "title_metadata.json", target)
    save(root / "container-index.json", [{"blobs": [{"fileName": KEY}]}])
    entries = {"story": ATOM1, "icon": ATOM2}
    save(original / "manifest.raw.json", {"atoms": entries})
    files = []
    for i, (key, ref) in enumerate(entries.items()):
        rel = f"containers/0000/atoms/{i:04d}.bin"
        value = key.encode("ascii")
        (root / rel).write_bytes(value)
        files.append(dict(name=key, atom=ref, path=rel, size=len(value), sha256=sha(value)))
    inventory = {
        f.relative_to(root).as_posix(): dict(size=f.stat().st_size, sha256=file_sha(f))
        for f in root.rglob("*")
        if f.is_file()
    }
    record = dict(
        container=dict(fileName=KEY, displayName="Example"),
        etag="1",
        manifest_path="containers/0000/manifest.raw.json",
        manifest_fingerprint=sha(encode(sorted(entries.items()))),
        atoms=files,
    )
    save(
        root / "backup.json",
        dict(
            schema=1, complete=True, target=target, environment="mock", containers=[record], files=inventory
        ),
    )
    index = []
    for key in entries:
        rel = "editable/" + key
        (root / rel).write_bytes(b"edited" if key == "story" else b"icon")
        index.append(dict(name=key, path=rel))
    save(
        root / "workspace.json",
        dict(
            schema=1,
            target=target,
            backup_sha256=file_sha(root / "backup.json"),
            containers=[dict(name=KEY, files=index)],
        ),
    )
    return root


def pack(folder):
    dest = folder.with_suffix(".zip")
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for p in folder.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(folder).as_posix())
    return dest


@pytest.mark.parametrize("as_zip", [True, False])
@pytest.mark.parametrize("drafts", [True, False])
def test_import_classic_keeps_originals_and_edits(service, tmp_path, as_zip, drafts):
    source = classic(tmp_path / "old", service.game)
    if not drafts:
        (source / "workspace.json").unlink()
        for p in (source / "editable").iterdir():
            p.unlink()
    hashes = {p: file_sha(p) for p in source.rglob("*") if p.is_file()}
    path = pack(source) if as_zip else source
    with pytest.raises(Fault):
        local.catalog(path, "zip" if as_zip else "folder")
    service.import_archive(path)
    assert all(file_sha(p) == digest for p, digest in hashes.items())
    batch = ws.load(service.active(), service.game, full=True)
    assert batch["kind"] == "import"
    assert service.edit_path(KEY, "story").read_bytes() == (b"edited" if drafts else b"story")
    assert service.edit_path(KEY, "icon").read_bytes() == b"icon"
    assert service.active() != source
    assert not service.session.current and service.session.viewing


@pytest.mark.parametrize(
    "damage",
    ["account", "environment", "manifest", "atom", "missing", "pointer", "incomplete", "extras", "identity"],
)
def test_untrusted_legacy_source_never_admitted(service, tmp_path, damage):
    f = classic(tmp_path / "old", service.game)
    header = read(f / "backup.json")
    edits = read(f / "workspace.json")
    if damage == "account":
        header["target"]["xuid"] = "666"
    elif damage == "environment":
        header["environment"] = "microsoft-live"
    elif damage == "manifest":
        header["containers"][0]["manifest_fingerprint"] = "bad"
    elif damage == "atom":
        (f / "containers/0000/atoms/0000.bin").write_bytes(b"WRONG")
    elif damage == "missing":
        (f / "editable/story").unlink()
    elif damage == "pointer":
        edits["containers"][0]["files"][0]["path"] = "editable/../title_metadata.json"
    elif damage == "incomplete":
        header["complete"] = False
    elif damage == "extras":
        (f / "editable/extra").write_bytes(b"extra")
    elif damage == "identity":
        edits["target"]["pfn"] = "Another.Family_other"
    save(f / "backup.json", header)
    edits["backup_sha256"] = file_sha(f / "backup.json")
    save(f / "workspace.json", edits)
    with pytest.raises(Fault):
        service.import_archive(pack(f))
    assert not service.lib.batches(service.game)
    assert not service.session.active()


def test_original_setting_remains_unchanged_and_demo_does_not_use_it(tmp_path):
    folder = tmp_path / "first"
    settings = tmp_path / "settings.json"
    save(settings, dict(backupRoot=str(folder), current="legacy"))
    old = file_sha(settings)
    app = Service(tmp_path, "xbox")
    try:
        assert app.root == folder
        app.set_root(tmp_path / "second")
        app.set_mode("demo")
        assert app.root == tmp_path / "backups"
        app.set_mode("xbox")
        assert app.root == tmp_path / "second"
        assert file_sha(settings) == old
    finally:
        app.close()
