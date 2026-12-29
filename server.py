"""Local stdio bridge and watcher for the BranchView macOS window."""
from __future__ import annotations

from contextlib import closing
import fcntl
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex_api
import naming
from reader import Reader

HOME = Path.home() / ".codex"
DATA = Path.home() / "Library" / "Application Support" / "枝图"
ERROR_MESSAGES = {
    "service_unavailable": "无法读取本机索引。请打开 Codex，再刷新。",
    "model_required": "请先选择一个本地模型，再开启自动命名。",
    "invalid_endpoint": "模型服务地址必须是本机 HTTP 地址。",
    "invalid_model": "模型名称无效，请重新选择。",
    "invalid_provider": "不支持的本地模型服务。",
    "invalid_language": "不支持的命名语言。",
    "model_unavailable": "本机模型服务暂不可用，已保留原名。",
    "invalid_model_output": "本机模型返回格式无效，已保留原名。",
    "invalid_title": "建议标题与已有名称重复或格式异常，保留原名。",
    "waiting_for_content": "等待分支里出现第一条新问题。",
    "generation_failed": "本机模型暂时没有给出可用标题。",
    "history_unavailable": "命名历史暂时不可读，已暂停写入。",
}
ERROR_MESSAGES_EN = {
    "service_unavailable": "Cannot load the local index. Open Codex and refresh.",
    "model_required": "Choose a local model before enabling automatic naming.",
    "invalid_endpoint": "The model endpoint must be an HTTP address on this Mac.",
    "invalid_model": "The model name is invalid.",
    "invalid_provider": "This local model provider is not supported.",
    "invalid_language": "This naming language is not supported.",
    "model_unavailable": "The local model service is unavailable. The original title was kept.",
    "invalid_model_output": "The local model returned an invalid format. The original title was kept.",
    "waiting_for_content": "The branch has no new request yet.",
    "invalid_title": "The generated title was not safe or distinct, so the original title was kept.",
    "generation_failed": "The title could not be generated and the original title was kept.",
    "history_unavailable": "The naming history is unavailable, so title writes are paused.",
}


def fingerprint(row):
    return hashlib.sha256(json.dumps(row["turns"], ensure_ascii=False).encode()).hexdigest()


def display(row):
    return row["name"] or row["title"].strip()[:100] or "未命名对话"


def known_default(row, history, receipt):
    # App-server forks of untitled parents may have a single name event.
    # Trust only the exact event sequence we witnessed before opening Codex.
    if receipt:
        entries = history.get(row["id"], [])
        return (row["parent"] == receipt["parent"] and row["name"] == receipt["name"]
                and bool(entries) and entries[-1][1] == row["name"]
                and [at for at, _ in entries] == receipt["times"])
    return naming.is_default(row, history)


def status(row, history, record, now, receipt=None):
    if not row["parent"]:
        return "root"
    if record:
        if row["name"] == record["title"] and record.get("stage") in {"applied", "writing", "restoring"}:
            return "auto"
        if record.get("stage") in {"restored", "restoring"} and row["name"] == record["old"]:
            return "restored"
        if record.get("stage") == "applied" or record.get("stage") == "restored":
            return "keep"
    if row["archived"] or not known_default(row, history, receipt):
        return "keep"
    if (not row["count"] or row["active"] or now - row["updated"] < 12
            or row.get("forkConfidence") == "unknown"):
        return "waiting"
    if record and record.get("stage") in {"writing", "failed"}:
        if record.get("check") == fingerprint(row):
            return "failed"
    return "default"


class BranchService:
    def __init__(self, home=HOME, folder=DATA):
        self.home = Path(home)
        self.folder = Path(folder)
        self.path = self.folder / "titles.json"
        self.state = {"enabled": False, "records": {}, "naming": dict(naming.DEFAULT_CONFIG),
                      "enabledByUser": False, "schemaVersion": 2}
        if self.path.is_file():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                loaded = {}
            if isinstance(loaded, dict):
                self.state.update(loaded)
            # Legacy files only had an enabled boolean. Treat an old true
            # value as an unconfirmed preference and disable it on migration.
            if not isinstance(loaded, dict) or loaded.get("enabledByUser") is not True:
                if self.state.get("enabled") is True:
                    self.state["legacyEnabled"] = True
                self.state["enabled"] = False
                self.state["enabledByUser"] = False
            try:
                self.state["naming"] = naming.normalise_config(self.state.get("naming"))
            except naming.NamingError:
                self.state["naming"] = dict(naming.DEFAULT_CONFIG)
            if not self.state["naming"]["model"] or self.state.get("enabled") is not True:
                self.state["enabled"] = False
            self.state.setdefault("records", {})
        self.reader = Reader(self.home)
        self.rows = {}
        self.history = {}
        self.anchors = {}
        self.checked = 0
        self.problem = ""
        self.problem_code = ""
        self.busy = ""
        self.revision = 0
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.retry_at = 0

    def save(self):
        self.folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            os.fchmod(f.fileno(), 0o600)
            json.dump(self.state, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(self.path)
        self.revision += 1

    def refresh(self):
        with self.lock:
            rows = {r["id"]: r for r in self.reader.scan(include_standalone=True)}
            self.restore_anchors(rows)
            problem = ""
            try:
                history = naming.title_history(self.home)
            except (OSError, KeyError, ValueError, TypeError):
                history = {}
                problem = "命名历史暂时不可读，已暂停写入。"
            if self.rows != rows or self.history != history or self.problem != problem:
                self.revision += 1
            self.rows, self.history = rows, history
            self.checked = time.time()
            self.problem = problem
            self.problem_code = "history_unavailable" if problem else ""

    def current(self, row):
        if row["id"] == self.busy:
            return "busy"
        return status(row, self.history, self.state["records"].get(row["id"]), time.time(),
                      self.state.get("forkDefaults", {}).get(row["id"]))

    def public(self, row):
        data = {k: row[k] for k in (
            "id", "parent", "created", "updated", "archived", "project",
            "forkRole", "forkTurn", "forkConfidence", "count", "active")}
        data["title"] = display(row)
        data["untitled"] = not (row["name"] or row["title"].strip())
        data["projectId"] = row.get("projectId", "")
        data["projectPosition"] = row.get("projectPosition", 0)
        data["missing"] = row.get("missing", False)
        data["agentSource"] = row.get("agentSource", False)
        data["first"] = row["first"][:600]
        data["last"] = row["last"][:360]
        data["fork"] = row["fork"][-600:]
        if row.get("quote"):
            data["quote"] = row["quote"]
            data["quoteTurn"] = row["quoteTurn"]
            data["quoteRole"] = row["quoteRole"]
        data["status"] = kind = self.current(row)
        rec = self.state["records"].get(row["id"], {})
        if kind in ("auto", "restored"):
            data.update(original=rec["old"], summary=rec.get("summary", ""), changed=rec["time"])
        if kind == "failed":
            data["note"] = rec.get("note", "上次写入未确认，请核对标题后重试。")
            data["noteCode"] = rec.get("noteCode", "generation_failed")
        return data

    def snapshot(self, previous=None):
        with self.lock:
            version = [self.revision, self.busy, self.problem, int(self.checked)]
            result = {"version": version, "checked": int(self.checked),
                      "enabled": self.state["enabled"], "error": self.problem,
                      "errorCode": self.problem_code if self.problem else "",
                      "naming": {**self.state.get("naming", naming.DEFAULT_CONFIG),
                                 "model": self.state.get("naming", {}).get("model", "")},
                      "errorMessages": {code: {"zh": text, "en": ERROR_MESSAGES_EN.get(code, text)}
                                        for code, text in ERROR_MESSAGES.items()}}
            if previous != version:
                result["rows"] = [self.public(r) for r in self.rows.values()]
            return result

    def write(self, row, title, summary, expected_config=None):
        """Check the latest index and journal the original before any external write."""
        with self.lock:
            if not self.state["enabled"] or self.problem:
                return False
            if expected_config is not None and self.state.get("naming") != expected_config:
                return False
            tid = row["id"]
            prior = self.state["records"].get(tid)
            fresh = naming.title_history(self.home)
            receipt = self.state.get("forkDefaults", {}).get(tid)
            if status(row, fresh, prior, time.time(), receipt) != "default":
                return False
            with closing(sqlite3.connect((self.home / "state_5.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
                live = db.execute("SELECT name, updated_at, archived FROM threads WHERE id=?", (tid,)).fetchone()
            if live != (row["name"], row["updated"], 0):
                return False
            if any(m["parent"] == row["parent"] and display(m) == title for m in self.rows.values()):
                raise naming.NamingError("与同级标题重复，已保留原名。")
            rec = {"title": title, "summary": summary, "old": row["name"],
                   "stage": "writing", "check": fingerprint(row), "time": int(time.time())}
            self.state["records"][tid] = rec
            self.save()
            codex_api.rename(tid, row["name"], title, home=self.home)
            rec["stage"] = "applied"
            row["name"] = title
            self.save()
            return True

    def restore(self, row):
        tid = row["id"]
        rec = self.state["records"].get(tid)
        if not rec or self.current(row) != "auto":
            raise ValueError("原会话标题已经变化，未覆盖。")
        rec["stage"] = "restoring"
        self.save()
        codex_api.rename(tid, rec["title"], rec["old"], home=self.home)
        rec["stage"] = "restored"
        row["name"] = rec["old"]
        self.save()

    def work_one(self):
        with self.lock:
            if not self.state["enabled"] or self.problem or self.retry_at > time.time():
                return False
            row = max((r for r in self.rows.values() if self.current(r) == "default"),
                      key=lambda r: r["created"], default=None)
            if not row:
                return False
            tid = self.busy = row["id"]
            parent = self.rows.get(row["parent"])
            siblings = [display(m) for m in self.rows.values()
                        if m["parent"] == row["parent"] and m["id"] != tid]
            expected_config = dict(self.state.get("naming", naming.DEFAULT_CONFIG))
        try:
            title, summary = naming.generate(row, display(parent) if parent else "", siblings,
                                             config=expected_config)
            with self.lock:
                if not self.write(row, title, summary, expected_config):
                    self.wake.set()
                    return False
        except (naming.NamingError, codex_api.CodexApiError, OSError, ValueError) as e:
            with self.lock:
                if not self.state["enabled"] or self.state.get("naming") != expected_config:
                    return False
                if isinstance(e, naming.NamingError):
                    if e.code in {"model_unavailable", "invalid_model_output"}:
                        self.retry_at = time.time() + 180
                        self.problem = str(e)
                        self.problem_code = e.code
                        return False
                    self.state["records"][tid] = {"stage": "failed", "check": fingerprint(row),
                                                "note": str(e), "noteCode": e.code,
                                                "title": "", "old": row["name"]}
                else:
                    rec = self.state["records"].setdefault(tid, {"stage": "failed", "title": "",
                          "old": row["name"], "check": fingerprint(row)})
                    rec["note"] = "Codex 未确认写入。请检查当前标题，手动更改的标题会保留。"
                self.save()
        finally:
            with self.lock:
                self.busy = ""
                self.revision += 1
        return True

    def run(self):
        while True:
            self.wake.clear()
            try:
                self.refresh()
                if self.retry_at > time.time():
                    self.problem = "正在等待本机模型服务，稍后会自动重试。"
                    self.problem_code = "model_unavailable"
                while not self.wake.is_set() and self.work_one():
                    if time.time() - self.checked > 25:
                        self.refresh()
            except Exception as exc:
                self.problem = f"暂时无法更新本机索引（{type(exc).__name__}）。请确认 Codex 已启动，再刷新。"
                self.problem_code = "service_unavailable"
            self.wake.wait(25)

    @staticmethod
    def open_thread(tid):
        url = codex_api.thread_url(str(uuid.UUID(tid)))
        subprocess.run(["/usr/bin/open", url], check=True, timeout=6, capture_output=True)

    def transcript(self, tid):
        """Number visible turns without treating progress updates as new turns."""
        items = self.reader.transcript(tid)
        last = None
        number = 0
        for item in items:
            marker = (item["owner"], item["turnId"])
            if marker != last or (not item["turnId"] and item["role"] == "user"):
                number += 1
                last = marker
            item["turn"] = number
        return items

    @staticmethod
    def anchor_text(item, anchor):
        start = anchor["start"]
        text = item["text"][start:start+anchor["length"]]
        return text if hashlib.sha256(text.encode()).hexdigest() == anchor["digest"] else ""

    def restore_anchors(self, rows):
        # Store only a reference and a checksum. Never cache another copy of
        # the conversation in the preferences file.
        parents = {}
        for child, anchor in self.state.get("anchors", {}).items():
            row = rows.get(child)
            if not row or row["parent"] != anchor["owner"]:
                continue
            parent = anchor["owner"]
            revision = (rows.get(parent, {}).get("updated"), anchor["digest"])
            cached = self.anchors.get(child)
            if not cached or cached[0] != revision:
                if parent not in parents:
                    parents[parent] = {m["id"]: m for m in self.transcript(parent)}
                item = parents[parent].get(anchor["messageId"])
                if not item or item["turnId"] != anchor["turnId"]:
                    continue
                quote = self.anchor_text(item, anchor)
                if not quote:
                    continue
                cached = self.anchors[child] = (revision, quote, item["role"], item["turn"])
            row.update(quote=cached[1], quoteRole=cached[2], quoteTurn=cached[3])

    def validate_anchor(self, tid, selected):
        if not isinstance(selected, dict):
            raise ValueError("请重新选择原话。")
        quote, start = selected.get("quote"), selected.get("start")
        if (not isinstance(quote, str) or not quote.strip() or len(quote) > 2000
                or type(start) is not int or start < 0):
            raise ValueError("请在同一条消息内选择 1 到 2000 个字。")
        item = next((m for m in self.transcript(tid) if m["id"] == selected.get("messageId")), None)
        if (not item or item["owner"] != selected.get("owner") or not item["turnId"]
                or item["turnId"] != selected.get("turnId") or item["turn"] != selected.get("turn")
                or item["text"][start:start+len(quote)] != quote):
            raise ValueError("原话或轮次已变化，请刷新完整对话后重新选择。")
        if item["status"] not in {"completed", "interrupted", "failed"}:
            raise ValueError("无法确认这轮对话已经结束，请选择其他轮次。")
        return {"owner": item["owner"], "turnId": item["turnId"], "messageId": item["id"],
                "start": start, "length": len(quote), "digest": hashlib.sha256(quote.encode()).hexdigest()}

    def fork(self, tid, selected=None):
        # The caller holds the same lock as the automatic naming worker.
        self.refresh()
        anchor = None
        options = {}
        if selected is not None:
            anchor = self.validate_anchor(tid, selected)
            tid = anchor["owner"]
            options["last_turn_id"] = anchor["turnId"]
        row = self.rows.get(tid)
        if not row or row.get("missing") or row["archived"]:
            raise ValueError("会话已归档或不在本机，无法新建分支。")
        if row["active"] and not anchor:
            raise ValueError("这条会话还在运行，等回复结束后再分叉。")
        parent_name = display(row)
        default_base = parent_name
        if known_default(row, self.history, self.state.get("forkDefaults", {}).get(tid)):
            default_base = parent_name.rsplit(" (", 1)[0]
        used = {display(r) for r in self.rows.values()}
        used.update(rec.get("old") for rec in self.state["records"].values())
        number = 2
        while f"{default_base} ({number})" in used:
            number += 1
        name = f"{default_base} ({number})"
        try:
            result = codex_api.fork_thread(str(uuid.UUID(tid)), name,
                                           row.get("projectId", ""), home=self.home, **options)
        except (codex_api.CodexApiError, OSError) as exc:
            self.wake.set()
            raise ValueError("Codex 未确认创建结果。请先刷新会话列表，避免重复创建。") from exc
        child_id = str(uuid.UUID(result["id"]))
        if child_id == tid:
            raise ValueError("未能确认新分支，请先刷新会话列表。")
        notes = [result["warning"]] if result.get("warning") else []
        # A fork has already been created. Metadata or launch failures must
        # never cause the client to repeat this operation.
        try:
            if anchor:
                self.state.setdefault("anchors", {})[child_id] = anchor
                self.save()
            self.refresh()
            entries = self.history.get(child_id, [])
            if result["numbered"]:
                if (len(entries) in (1, 2) and entries[-1][1] == name
                        and (len(entries) == 1 or entries[0][1] == parent_name)):
                    self.state.setdefault("forkDefaults", {})[child_id] = {
                        "parent": tid, "name": name, "times": [t for t, _ in entries]}
                    self.save()
                elif not naming.is_default(self.rows.get(child_id, {}), self.history):
                    notes.append("编号记录不完整，暂时保留标题。")
        except (OSError, ValueError, KeyError, sqlite3.Error, RuntimeError):
            notes.append("本机索引暂未同步，请稍后刷新。")
        self.wake.set()
        if anchor:
            # The native bridge supplies the quote directly to NSWorkspace
            # instead of passing private text in command-line arguments.
            return {"id": child_id, "draft": selected["quote"], "warning": " ".join(notes),
                    "snapshot": self.snapshot()}
        try:
            self.open_thread(child_id)
            opened = True
        except (OSError, subprocess.SubprocessError):
            opened = False
            notes.append("未能打开 Codex，请在新分支详情中再次打开。")
        return {"id": child_id, "opened": opened, "warning": " ".join(notes),
                "snapshot": self.snapshot()}

    def handle(self, method, params):
        if method == "snapshot":
            return self.snapshot(params.get("version"))
        if method == "models":
            # Discovery is a local HTTP request. Do not hold the service lock
            # while it runs so refresh and the naming worker keep progressing.
            with self.lock:
                config = {**self.state.get("naming", naming.DEFAULT_CONFIG), **params}
            try:
                return naming.list_models(config)
            except naming.NamingError as exc:
                raise ValueError(ERROR_MESSAGES.get(exc.code, str(exc))) from exc
        with self.lock:
            if method == "refresh":
                self.retry_at = 0
                self.wake.set()
                return True
            if method == "automatic":
                config = dict(self.state.get("naming", naming.DEFAULT_CONFIG))
                for key in ("provider", "endpoint", "model", "language"):
                    if key in params:
                        config[key] = params[key]
                try:
                    config = naming.normalise_config(config)
                except naming.NamingError as exc:
                    raise ValueError(ERROR_MESSAGES.get(exc.code, str(exc))) from exc
                requested = params.get("enabled")
                if requested is True and not config["model"]:
                    raise ValueError(ERROR_MESSAGES["model_required"])
                self.state["naming"] = config
                self.state["enabled"] = requested is True
                self.state["enabledByUser"] = True
                self.problem = ""
                self.problem_code = ""
                self.save()
                self.retry_at = 0
                self.wake.set()
                return self.snapshot()
            if method == "search":
                term = str(params.get("term", "")).strip().lower()
                return [r["id"] for r in self.rows.values()
                        if term and any(term in r.get(k,"").lower() for k in ("first", "fork", "last", "quote"))]
            tid = params.get("id")
            if tid not in self.rows:
                raise ValueError("找不到会话，请刷新后再试。")
            row = self.rows[tid]
            if method == "fork":
                return self.fork(tid)
            if method == "transcript":
                return self.transcript(tid)
            if method == "forkAt":
                if not params.get("selection"):
                    raise ValueError("请选择要引用的原话。")
                return self.fork(tid, params["selection"])
            if method == "open":
                self.open_thread(tid)
                return True
            if method == "text":
                return {key: row[key] for key in ("fork", "first", "last")}
            if method == "restore":
                self.restore(row)
            elif method == "retry" and self.current(row) == "failed":
                del self.state["records"][tid]
                self.save()
            else:
                raise ValueError("操作已失效，请刷新后再试。")
            self.wake.set()
            return self.snapshot()


def main():
    os.umask(0o077)
    DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (DATA / "running.lock").open("a") as guard:
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(json.dumps({"error": "枝图已在另一个窗口运行。"}), flush=True)
            return
        app = BranchService()
        threading.Thread(target=app.run, daemon=True).start()
        for line in sys.stdin:
            req = {}
            try:
                req = json.loads(line)
                reply = {"result": app.handle(req["method"], req.get("params", {}))}
            except ValueError as exc:
                reply = {"error": str(exc)}
            except codex_api.TitleChanged:
                reply = {"error": "检测到标题已在 Codex 中变化，未覆盖。"}
                app.wake.set()
            except Exception:
                reply = {"error": "操作未确认，请刷新后核对。"}
                app.wake.set()
            reply["id"] = req.get("id")
            print(json.dumps(reply, ensure_ascii=False, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
