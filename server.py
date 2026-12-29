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


def fingerprint(row):
    return hashlib.sha256(json.dumps(row["turns"], ensure_ascii=False).encode()).hexdigest()


def display(row):
    return row["name"] or row["title"].strip()[:100] or "未命名对话"


def status(row, history, record, now):
    if not row["parent"]:
        return "root"
    if record:
        if row["name"] == record["title"] and record.get("stage") in {"applied", "writing", "restoring"}:
            return "auto"
        if record.get("stage") in {"restored", "restoring"} and row["name"] == record["old"]:
            return "restored"
        if record.get("stage") == "applied" or record.get("stage") == "restored":
            return "keep"
    if row["archived"] or not naming.is_default(row, history):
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
        self.state = {"enabled": True, "records": {}}
        if self.path.is_file():
            self.state = json.loads(self.path.read_text(encoding="utf-8"))
        self.reader = Reader(self.home)
        self.rows = {}
        self.history = {}
        self.checked = 0
        self.problem = ""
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
            rows = {r["id"]: r for r in self.reader.scan()}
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

    def current(self, row):
        if row["id"] == self.busy:
            return "busy"
        return status(row, self.history, self.state["records"].get(row["id"]), time.time())

    def public(self, row):
        data = {k: row[k] for k in (
            "id", "parent", "created", "updated", "archived", "project",
            "forkRole", "forkTurn", "forkConfidence", "count", "active")}
        data["title"] = display(row)
        data["missing"] = row.get("missing", False)
        data["agentSource"] = row.get("agentSource", False)
        data["first"] = row["first"][:600]
        data["last"] = row["last"][:360]
        data["fork"] = row["fork"][-600:]
        data["status"] = kind = self.current(row)
        rec = self.state["records"].get(row["id"], {})
        if kind in ("auto", "restored"):
            data.update(original=rec["old"], summary=rec.get("summary", ""), changed=rec["time"])
        if kind == "failed":
            data["note"] = rec.get("note", "上次写入未确认，请核对标题后重试。")
        return data

    def snapshot(self, previous=None):
        with self.lock:
            version = [self.revision, self.busy, self.problem, int(self.checked)]
            result = {"version": version, "checked": int(self.checked),
                      "enabled": self.state["enabled"], "error": self.problem}
            if previous != version:
                result["rows"] = [self.public(r) for r in self.rows.values()]
            return result

    def write(self, row, title, summary):
        """Check the latest index and journal the original before any external write."""
        with self.lock:
            if not self.state["enabled"] or self.problem:
                return False
            tid = row["id"]
            prior = self.state["records"].get(tid)
            fresh = naming.title_history(self.home)
            if status(row, fresh, prior, time.time()) != "default":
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
        try:
            title, summary = naming.generate(row, display(parent) if parent else "", siblings)
            with self.lock:
                if not self.write(row, title, summary):
                    self.wake.set()
                    return False
        except (naming.NamingError, codex_api.CodexApiError, OSError, ValueError) as e:
            with self.lock:
                if isinstance(e, naming.NamingError):
                    if "Ollama" in str(e):
                        self.retry_at = time.time() + 180
                        self.problem = str(e)
                        return False
                    self.state["records"][tid] = {"stage": "failed", "check": fingerprint(row),
                                                "note": str(e), "title": "", "old": row["name"]}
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
                    self.problem = "正在等待本机 Ollama，稍后会自动重试。"
                while not self.wake.is_set() and self.work_one():
                    if time.time() - self.checked > 25:
                        self.refresh()
            except Exception as exc:
                self.problem = f"暂时无法更新本机索引（{type(exc).__name__}）。请确认 Codex 已启动，再刷新。"
            self.wake.wait(25)

    def handle(self, method, params):
        if method == "snapshot":
            return self.snapshot(params.get("version"))
        with self.lock:
            if method == "refresh":
                self.retry_at = 0
                self.wake.set()
                return True
            if method == "automatic":
                self.state["enabled"] = params.get("enabled") is True
                self.save()
                self.retry_at = 0
                self.wake.set()
                return self.snapshot()
            if method == "search":
                term = str(params.get("term", "")).strip().lower()
                return [r["id"] for r in self.rows.values()
                        if term and any(term in r[k].lower() for k in ("first", "fork", "last"))]
            tid = params.get("id")
            if tid not in self.rows:
                raise ValueError("找不到会话，请刷新后再试。")
            row = self.rows[tid]
            if method == "open":
                url = codex_api.thread_url(str(uuid.UUID(tid)))
                subprocess.run(["/usr/bin/open", url], check=True, timeout=6, capture_output=True)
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
