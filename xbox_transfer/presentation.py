from __future__ import annotations

import re
from functools import lru_cache

SUFFIXES = ("完成", "待核对", "失败")
LEADS = ("读取容器 · ", "写回容器 · ", "下载文件 · ", "回读校验 · ")
STATES = ("未提交", "未写入", "版本不同", "提交中断", "已核实", "待核对")
REASONS = ("图片请求或解码失败", "目录未返回准确匹配的图片，或接口暂不可用", "未取得可用图像")
PLACEHOLDER = re.compile(r"\{(\d+)\}")


@lru_cache(maxsize=3)
def templates(keys):
    patterns = []
    for key in keys:
        if "{0}" in key and key not in ("{0}" + s for s in SUFFIXES):
            chunks = re.split(r"\{\d+\}", key)
            pattern = r"(.{1,400}?)".join(re.escape(s) for s in chunks)
            patterns.append((re.compile(pattern), key))
    return sorted(patterns, key=lambda entry: entry[0].groups)


class Text:
    def __init__(self, languages):
        self.dictionary = languages.current["strings"]
        self.patterns = (
            templates(tuple(k for k in languages.default if "{0}" in k)) if self.dictionary else []
        )

    def get(self, key, *args):
        word = self.dictionary.get(key, key)
        if not args:
            return word
        return PLACEHOLDER.sub(lambda m: str(args[int(m[1])]), word)

    def render(self, value):
        if not self.dictionary or not isinstance(value, str) or not value:
            return value
        if value in self.dictionary:
            return self.get(value)
        if "\n" in value:
            return "\n".join(self.render(line) for line in value.splitlines())
        for operation in ("ListContainers · ", "ReadManifest · ", "DownloadAtom · "):
            if value.startswith(operation):
                return operation + self.render(value[len(operation) :])
        for key in LEADS:
            if value.startswith(key):
                return self.get(key) + value[len(key) :]
        for word in STATES + REASONS:
            if value.endswith(" · " + word):
                return value[: -len(word)] + self.get(word)
        for ending in SUFFIXES:
            if value.endswith(ending):
                prefix = value[: -len(ending)]
                if prefix in self.dictionary:
                    return self.get("{0}" + ending, self.get(prefix))
        if len(value) < 1600:
            for p, k in self.patterns:
                match = p.fullmatch(value)
                if match:
                    return self.get(k, *match.groups())
        if "。" in value[:-1]:
            parts = re.split("(?<=。)", value)
            return " ".join(self.render(part.strip()) for part in parts if part.strip())
        return value

    def message(self, record, names):
        record["title"] = self.render(record["title"])
        body = record["body"]
        prefix = names.get(record.get("game"), "")
        prefix = prefix + " · " if prefix and body.startswith(prefix + " · ") else ""
        record["body"] = prefix + self.render(body[len(prefix) :])
        if "diagnostics" in record:
            record["diagnostics"] = self.render(record["diagnostics"])

    def present(self, result, service, op):
        state = result.get("state", {})
        for item in state.get("notifications", []):
            if item["operation"] != "tag":
                continue
            for old, new in (("已收藏", "已加入待办清单"), ("已取消收藏", "已移出待办清单")):
                if item["body"] == old or item["body"].endswith(" · " + old):
                    item["body"] = item["body"][: -len(old)] + new
                    item["diagnostics"] = "\n".join(
                        new if line == old else line for line in item["diagnostics"].split("\n")
                    )
        if not self.dictionary:
            return result
        error = result.get("error")
        if error:
            error["message"] = self.render(error["message"])
            error["detail"] = self.render(error.get("detail", ""))
        if op == "check" and result.get("value"):
            result["value"] = {k: self.render(v) for k, v in result["value"].items()}
        if op == "preview" and result.get("value"):
            for item in result["value"]["containers"]:
                if item.get("knownSlot"):
                    item["label"] = self.render(item["label"])
        names = {g.key: g.name for g in service.games.values()}
        for x in state.get("notifications", []):
            self.message(x, names)
        if note := result.get("notice"):
            row = next((x for x in state.get("notifications", []) if x["seq"] == note["seq"]), None)
            if row:
                note.update(title=row["title"], body=row["body"])
            else:
                self.message(note, names)
        for r in state.get("events", []):
            r.update(label=self.render(r["label"]), status=self.render(r["status"]))
        if session := state.get("round"):
            session["warning"] = self.render(session["warning"])

            def slot(data):
                d = data.copy()
                if "error" in d:
                    d["error"] = self.render(d["error"])
                if state["env"] != "xbox" or d.get("knownSlot"):
                    d["label"] = self.render(data["label"])
                return d

            session["slots"] = [slot(x) for x in session["slots"]]
            former = None
            for name in ("active", "current"):
                if batch := session.get(name):
                    if batch is not former:
                        batch["slots"] = [slot(x) for x in batch["slots"]]
                    former = batch
        return result
