from __future__ import annotations

import json
import os
import re
import subprocess
import uuid
from pathlib import Path

from .model import Fault, require

LANGUAGES = (("zh-CN", "简体中文"), ("de", "Deutsch"), ("en", "English"))
SOURCE = Path(__file__).with_name("translations.json")
MAX_CATALOG = 2 * 1024 * 1024
RISK = "我明白此页面的功能都是具有数据丢失与损坏风险的实验性操作，使用这些操作是风险自负的"
CONFIRM = "我确定"
FINAL = {
    "remove": "我确认删除选中的云存档",
    "clear": "我确认清空此游戏的全部云存档",
    "create": "我确认创建容器",
    "drop": "我确认删除选中的容器",
    "file": "我确认将文件上传到指定容器",
    "outside": "我确认将文件上传到容器外",
    "structure": "我确认查看存档目录结构",
    "undo": "我确认撤销上次删除",
}
KEYS = (RISK, CONFIRM, "我", *FINAL.values())


def open_editor(path):
    if os.name == "nt":
        root = Path(os.environ["SystemRoot"])
        for program in (root / "System32" / "notepad.exe", root / "notepad.exe"):
            if program.is_file():
                subprocess.Popen([str(program), str(path)], close_fds=True)
                return
    raise Fault("editor", "无法启动记事本。请在语言目录中打开模板。", str(path))


def parse_file(path, default):
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_CATALOG,
        "language_file",
        "语言文件过大或无法读取。",
    )
    source = path.read_text("utf-8-sig")
    payload = json.loads(
        "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("//"))
    )
    require(isinstance(payload, dict), "language_format", "语言文件格式不正确。")
    label = payload.get("name")
    strings = payload.get("strings")
    require(
        isinstance(label, str) and 0 < len(label.strip()) <= 56 and "\n" not in label,
        "language_name",
        "语言名称无效。",
    )
    require(isinstance(strings, dict), "language_strings", "缺少翻译字典。")
    tag = payload.get("locale", "zh-CN")
    require(
        isinstance(tag, str) and re.fullmatch(r"[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8}){0,3}", tag),
        "language_tag",
        "语言区域代码无效。",
    )
    clean = {}
    for key, value in strings.items():
        if key not in default or not value:
            continue
        require(
            isinstance(value, str) and len(value) < 4096 and not any(c in value for c in ("\x00", "<", ">")),
            "language_value",
            "存在无效的翻译。",
        )
        require(
            sorted(re.findall(r"\{[a-zA-Z0-9_]+\}", key)) == sorted(re.findall(r"\{[a-zA-Z0-9_]+\}", value)),
            "language_vars",
            "翻译中的占位符与原文不一致。",
            key,
        )
        clean[key] = value
    if label == payload.get("_templateName") and all(k == v for k, v in clean.items()):
        return None
    return dict(name=label.strip(), locale=tag, strings=clean)


class Languages:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        pairs = json.loads(SOURCE.read_text("utf8"))
        self.default = {key: key for key in pairs}
        self.entries = {}
        self.problems = []
        for code, label in LANGUAGES:
            dictionary = {} if code == "zh-CN" else {k: v[0 if code == "en" else 1] for k, v in pairs.items()}
            self.entries[code] = dict(name=label, locale=code, strings=dictionary)
        for path in sorted(self.directory.iterdir(), key=lambda p: p.name.casefold()):
            if path.suffix.casefold() not in {".json", ".jsonc"} or path.name.startswith("."):
                continue
            try:
                data = parse_file(path, self.default)
                if data:
                    self.entries["file:" + path.name] = data
            except (Fault, OSError, ValueError, UnicodeError, RecursionError) as exc:
                self.problems.append((path.name, str(exc)))
        self.code = "zh-CN"

    def choose(self, code):
        require(code in self.entries, "language", "请选择可用语言。")
        self.code = code

    @property
    def current(self):
        return self.entries[self.code]

    def can_confirm(self):
        if self.code == "zh-CN":
            return True
        pronoun = self.current["strings"].get("我", "")
        for key in KEYS:
            value = self.current["strings"].get(key, "")
            if key != "我" and value == key:
                return False
            if key in FINAL.values() and not value.startswith(pronoun):
                return False
            if not value or value.strip() != value or any(ord(c) < 32 for c in value):
                return False
        return True

    def public(self):
        return dict(
            current=self.code,
            confirmations=self.can_confirm(),
            finalPhrases={k: self.current["strings"].get(text, text) for k, text in FINAL.items()}
            if self.can_confirm() else {},
            locale=self.current["locale"],
            directory=str(self.directory),
            choices=[dict(code=k, name=v["name"]) for k, v in self.entries.items()],
            invalid=[x[0] for x in self.problems],
        )

    def template(self, opener=None):
        self.directory.mkdir(parents=True, exist_ok=True)
        leaf = "custom-" + uuid.uuid4().hex[:8]
        name = self.current["strings"].get("我的语言 ", "我的语言 ") + leaf[-4:]
        p = self.directory / (leaf + ".jsonc")
        instruction = {
            "zh-CN": f"请将此文件以 UTF-8 保存到 {self.directory} 目录，保留 .jsonc 后缀，重启 Xbox Save Transfer 后会出现在语言选项里。",
            "de": f"Diese Datei als UTF-8 mit der Endung .jsonc im Ordner {self.directory} speichern. Nach dem Neustart von Xbox Save Transfer erscheint die Sprache in der Liste.",
            "en": f"Save this UTF-8 .jsonc file in {self.directory} and restart Xbox Save Transfer to show this language in Settings.",
        }.get(
            self.code,
            f"Save as UTF-8 in {self.directory} with the .jsonc extension and restart Xbox Save Transfer.",
        )
        description = {
            "zh-CN": "修改 name 为语言名称，locale 为区域代码。只翻译 strings 中冒号右边的文字，保留 {占位符}。可直接按 Ctrl+S 保存。",
            "de": "Name und Gebietsschema unter name und locale eintragen. Unter strings nur Werte rechts ändern und {Platzhalter} beibehalten. Mit Strg+S speichern.",
            "en": "Edit name and locale. Translate only the values in strings. Keep {placeholders} intact. Press Ctrl+S to save.",
        }.get(self.code, "Edit name, locale and the values inside strings. Preserve {placeholders}.")
        confirmation = {
            "zh-CN": "请务必翻译 strings 开头的风险声明、“我确定”、“我”和所有最终确认句。每条最终确认句以译后的“我”开头，用户需按译文手动输入。",
            "de": "Übersetze am Anfang von strings den Risikohinweis, die Bestätigung, das Pronomen „ich“ und alle Bestätigungssätze. Jeder abschließende Satz beginnt mit dem übersetzten „Ich“ und muss genau so eingetippt werden.",
            "en": "Translate the risk statement, short confirmation, pronoun “I” and final confirmation sentences at the start of strings. Start each final sentence with the translated “I”. Users must type the exact wording.",
        }
        description += " " + confirmation.get(self.code, confirmation["en"])
        strings = {**{k: k for k in KEYS}, **self.default}
        body = dict(name=name, locale="zh-CN", _templateName=name, strings=strings)
        with p.open("x", encoding="utf-8", newline="\n") as f:
            f.write("// " + instruction + "\n// " + description + "\n")
            json.dump(body, f, indent=2, ensure_ascii=False)
            f.write("\n")
        (opener or open_editor)(p)
        return p
