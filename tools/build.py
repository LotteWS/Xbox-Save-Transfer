from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from importlib import metadata
from pathlib import Path

import tree_sitter_javascript
from tree_sitter import Language, Parser

ROOT = Path(__file__).resolve().parents[1]
APP = "Xbox-Save-Transfer"
EDITION = "Mark 3"
DIST = ROOT / "dist" / EDITION
WORK = ROOT / "build"
BIN = APP + ".exe"
ARCHIVE = APP + "-" + EDITION.replace(" ", "")
BUNDLE = ARCHIVE + "-Portable-x64.zip"
SETUP = ARCHIVE + "-setup.exe"
ROOT_FILES = ("LICENSE", "NOTICE", "THIRD-PARTY-NOTICES.md")
RUNTIME = (
    "pywebview",
    "pywin32",
    "pillow",
    "httpx",
    "httpcore",
    "h11",
    "anyio",
    "idna",
    "bottle",
    "certifi",
    "pythonnet",
    "clr_loader",
    "cffi",
    "pycparser",
    "exceptiongroup",
    "proxy_tools",
    "typing_extensions",
    "setuptools",
    "packaging",
)
BUILD = (
    "pyinstaller",
    "pyinstaller-hooks-contrib",
    "altgraph",
    "pefile",
    "pywin32-ctypes",
    "tree-sitter",
    "tree-sitter-javascript",
)
UI = (
    "app.ico",
    "app.js",
    "index.html",
    "mark.svg",
    "part1-library.css",
    "part1-library.js",
    "part1-menus.css",
    "part2-game.css",
    "part2-notify.css",
    "part2-notify.js",
    "part2-router.js",
    "part3-detail.css",
    "part3-detail.js",
    "part3-picker.js",
    "part4-editor.js",
    "part4-send.js",
    "part4-sources.js",
    "part5-tools.css",
    "part5-tools.js",
    "part6-settings.css",
    "part6-settings.js",
    "part6-switch.js",
    "part7-frame.css",
    "part7-frame.js",
    "part8-labs.js",
    "part8-labs.css",
    "part9-update.js",
    "part9-update.css",
    "theme.css",
)
LICENSES = (
    "Microsoft-WebView2-LICENSE.txt",
    "Microsoft-WebView2-NOTICE.txt",
    "UPSTREAM-LICENSE.txt",
    "WebView-JavaScript.txt",
)
SCRIPTS = ("launch_xbox_app_broker.ps1", "native_storage_broker.ps1")


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for data in iter(lambda: f.read(1024 * 1024), b""):
            h.update(data)
    return h.hexdigest()


def licences(out):
    target = out / "licenses"
    target.mkdir(exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", target / "Python-LICENSE.txt")
    versions = [f"Python {platform.python_version()} {platform.machine()}"]
    for level, names in (("runtime", RUNTIME), ("build", BUILD)):
        for name in names:
            try:
                pkg = metadata.distribution(name)
            except metadata.PackageNotFoundError:
                if name in {"exceptiongroup", "setuptools"}:
                    continue
                raise
            versions.append(f"{level} {name}=={pkg.version}")
            relative = target / level / (name + "-" + pkg.version)
            for path in pkg.files or []:
                parts = path.parts
                if not parts or not parts[0].endswith(".dist-info"):
                    continue
                if len(parts) < 2:
                    continue
                if parts[1] == "licenses":
                    tail = parts[2:]
                elif path.name.lower().startswith(("license", "copying", "notice")):
                    tail = (path.name,)
                else:
                    continue
                if ".." in tail or not tail:
                    raise ValueError("Invalid package license path")
                dest = relative.joinpath(*tail)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(pkg.locate_file(path), dest)
    (target / "versions.txt").write_text("\n".join(versions) + "\n", encoding="utf8")


def shared_files(assembled):
    for folder, files in (("", ROOT_FILES), ("scripts", SCRIPTS), ("licenses", LICENSES)):
        for name in files:
            src = ROOT / folder / name
            dest = assembled / folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
    licences(assembled)


def compact_scripts(assembled):
    parser = Parser(Language(tree_sitter_javascript.language()))

    def nodes(node):
        if node.type == "comment":
            yield node
        for child in node.children:
            yield from nodes(child)

    for p in (assembled / "_internal" / "webview" / "js").rglob("*.js"):
        data = p.read_bytes()
        tree = parser.parse(data)
        if tree.root_node.has_error:
            raise RuntimeError(p.name)
        for node in reversed(list(nodes(tree.root_node))):
            replacement = b"\n" * node.text.count(b"\n") or b" "
            data = data[: node.start_byte] + replacement + data[node.end_byte :]
        result = parser.parse(data)
        if result.root_node.has_error or list(nodes(result.root_node)):
            raise RuntimeError(p.name)
        p.write_bytes(data)


def freeze(scratch):
    if (
        sys.platform != "win32"
        or platform.machine().lower() not in {"amd64", "x86_64"}
        or sys.maxsize <= 2**32
    ):
        raise SystemExit("Windows x64 and 64-bit Python are required.")
    for sub in ("out", "spec", "work"):
        (scratch / sub).mkdir()
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--noupx",
        "--name",
        APP,
        "--distpath",
        str(scratch / "out"),
        "--workpath",
        str(scratch / "work"),
        "--specpath",
        str(scratch / "spec"),
        "--icon",
        str(ROOT / "ui" / "app.ico"),
        "--version-file",
        str(ROOT / "tools" / "version.rc"),
        "--manifest",
        str(ROOT / "tools" / "windows.manifest"),
        "--add-data",
        str(ROOT / "xbox_transfer" / "translations.json") + os.pathsep + "xbox_transfer",
    ]
    for filename in UI:
        args += ["--add-data", str(ROOT / "ui" / filename) + os.pathsep + "ui"]
    for module in (
        "webview.platforms.winforms",
        "webview.platforms.edgechromium",
        "win32api",
        "win32con",
        "win32gui",
        "win32clipboard",
    ):
        args += ["--hidden-import", module]
    for module in (
        "pytest",
        "playwright",
        "numpy",
        "tkinter",
        "PyQt5",
        "PyQt6",
        "PySide2",
        "PySide6",
        "cefpython3",
        "matplotlib",
        "IPython",
        "setuptools.tests",
        "webview.platforms.qt",
        "webview.platforms.cef",
    ):
        args += ["--exclude-module", module]
    args.append(str(ROOT / "main.py"))
    subprocess.run(
        args, cwd=ROOT, check=True, env=dict(os.environ, PYINSTALLER_CONFIG_DIR=str(scratch / "cache"))
    )
    assembled = scratch / "out" / APP
    if not (assembled / BIN).is_file():
        raise FileNotFoundError(BIN)
    shared_files(assembled)
    compact_scripts(assembled)
    return assembled


def archive(path, files):
    with tempfile.NamedTemporaryFile(suffix=".zip", dir=WORK, delete=False) as tmp:
        archive_path = Path(tmp.name)
    try:
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED, compresslevel=8) as out:
            for p, rel in files:
                if p.is_symlink() or any(
                    x.lower() in {".local", ".venv", "__pycache__", ".git", "simulation", "backups"}
                    for x in rel.parts
                ):
                    raise RuntimeError(f"Unexpected file {rel}")
                if rel.as_posix() != "_internal/base_library.zip" and rel.suffix.lower() in {
                    ".sqlite",
                    ".sqlite3",
                    ".log",
                    ".zip",
                    ".webp",
                    ".bmp",
                    ".jpg",
                    ".png",
                    ".pyc",
                }:
                    raise RuntimeError(f"Unexpected content {rel}")
                out.write(p, (Path(APP) / rel).as_posix())
        with zipfile.ZipFile(archive_path) as check:
            if check.testzip() or len(set(check.namelist())) != len(check.namelist()):
                raise RuntimeError("ZIP failed integrity check")
        os.replace(archive_path, path)
    finally:
        archive_path.unlink(missing_ok=True)
    print(path.name, path.stat().st_size)


def compiler(path):
    if path:
        targets = [Path(path)]
    else:
        targets = [Path(shutil.which("ISCC.exe") or "ISCC.exe")]
        for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            if value := os.environ.get(variable):
                folder = Path(value)
                if variable == "LOCALAPPDATA":
                    folder /= "Programs"
                targets.append(folder / "Inno Setup 7" / "ISCC.exe")
    for file in targets:
        if file.is_file():
            return file.resolve()
    raise SystemExit("Inno Setup 7 is required. Specify --iscc PATH or --portable-only.")


def bundle(scratch, iscc):
    assembled = freeze(scratch)
    folder = scratch / "release" / APP
    shutil.copytree(assembled, folder, ignore=shutil.ignore_patterns("pywebview-android.jar"))
    portable = scratch / BUNDLE
    archive(portable, ((p, p.relative_to(folder)) for p in sorted(folder.rglob("*")) if p.is_file()))
    outputs = [portable]
    if iscc:
        subprocess.run(
            [
                str(iscc),
                "--quiet",
                "--no-ide-signtools",
                "--define=Payload=" + str(folder),
                "--output-dir=" + str(scratch),
                str(ROOT / "tools" / "setup.iss"),
            ],
            cwd=ROOT,
            check=True,
        )
        outputs.append(scratch / SETUP)
    sums = scratch / "SHA256SUMS.txt"
    with sums.open("w", encoding="utf8", newline="\n") as f:
        for package in outputs:
            print(digest(package), package.name, sep="  ", file=f)
    for package in [*outputs, sums]:
        os.replace(package, DIST / package.name)
        print(DIST / package.name)


def main():
    parser = argparse.ArgumentParser()
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--portable-only", action="store_true")
    options.add_argument("--iscc", type=Path)
    args = parser.parse_args()
    iscc = None if args.portable_only else compiler(args.iscc)
    for directory in (WORK, DIST.parent, DIST):
        if directory.resolve() != directory or not directory.is_relative_to(ROOT):
            raise RuntimeError("Unexpected build directory")
        directory.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="windows-", dir=WORK) as temp:
        bundle(Path(temp), iscc)


if __name__ == "__main__":
    main()
