"""Read Codex desktop conversation forks from the local, read-only index.

Codex keeps the authoritative fork marker in each rollout's ``session_meta``
record.  The SQLite state database is used for the cheap index query and the
history projection supplies the messages needed for the branch preview.
"""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any, Iterable

try:  # Python 3.15+ on macOS.  Older Python still reads the SQLite projection.
    from compression import zstd as _zstd
except ImportError:  # pragma: no cover - depends on the host interpreter
    _zstd = None


def _connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "\n".join(x for x in (_text(v) for v in value) if x)
    if isinstance(value, dict):
        for key in ("text", "input_text", "content", "value"):
            if key in value:
                found = _text(value[key])
                if found:
                    return found
    return ""


def _message(item_type: str, raw: str) -> tuple[str, str] | None:
    try:
        data = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None
    if item_type == "userMessage":
        text = _text(data.get("content", data.get("text", "")))
        role = "user"
    elif item_type == "agentMessage":
        text = _text(data.get("text", data.get("content", "")))
        role = "assistant"
    else:
        return None
    return role, text


class Reader:
    """Read conversation families without writing to Codex's databases."""

    def __init__(self, home: Path | None = None):
        self.home = Path(home or (Path.home() / ".codex"))
        self.state_path = self.home / "state_5.sqlite"
        self.history_path = self.home / "thread_history_1.sqlite"
        self._meta = {}
        self._messages_by_id = {}
        self._versions = {}

    def _session_meta(self, thread_id: str, rollout_path: str | None) -> dict[str, Any]:
        if not rollout_path:
            return {}
        cached = self._meta.get(thread_id)
        if cached and cached[0] == rollout_path:
            return cached[1]
        path = Path(rollout_path).expanduser()
        if not path.is_file():
            path = Path(str(path) + ".zst")
        try:
            if path.suffix == ".zst" and _zstd is None:
                raise RuntimeError("读取压缩的 Codex 会话需要支持 zstd 的 Python")
            with (_zstd.open(path, "rb") if path.suffix == ".zst" else path.open("rb")) as stream:
                record = json.loads(stream.readline())
            data = record.get("payload", record)
            if not isinstance(data, dict) or data.get("id", thread_id) != thread_id:
                return {}
            meta = {key: data.get(key) for key in ("forked_from_id", "forked_from_ordinal_exclusive")}
            self._meta[thread_id] = (rollout_path, meta)
            return meta
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _project_name(row: sqlite3.Row, projects: dict[str, str]) -> str:
        project_id = row["project_id"]
        if project_id and project_id in projects:
            return projects[project_id]
        cwd = row["cwd"] or ""
        return Path(cwd).name if cwd else ""

    def _rows(self) -> tuple[dict[str, sqlite3.Row], dict[str, str]]:
        with closing(_connect(self.state_path)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT id, source, rollout_path, name, substr(title,1,180) AS title, created_at, updated_at, "
                "archived, attached_thread_parent_id, cwd, project_id FROM threads "
                """WHERE source IN ('cli','vscode','{"custom":"atlas"}','{"custom":"chatgpt"}')"""
            ).fetchall()
            projects = {
                row["id"]: row["name"]
                for row in db.execute("SELECT id, name FROM projects")
            }
        return {row["id"]: row for row in rows}, projects

    def _messages(self, thread_ids: Iterable[str]) -> dict[str, list[dict[str, Any]]]:
        ids = list(dict.fromkeys(thread_ids))
        result: dict[str, list[dict[str, Any]]] = {key: [] for key in ids}
        if not ids or not self.history_path.is_file():
            return result
        placeholders = ",".join("?" for _ in ids)
        query = (
            "SELECT thread_id, item_id, rollout_ordinal, created_at_ms, item_type, item_json "
            f"FROM thread_items WHERE thread_id IN ({placeholders}) "
            "AND item_type IN ('userMessage', 'agentMessage') "
            "ORDER BY thread_id, rollout_ordinal"
        )
        with closing(_connect(self.history_path)) as db:
            for row in db.execute(query, ids):
                parsed = _message(row[4], row[5])
                if parsed is None or not parsed[1]:
                    continue
                result[row[0]].append(
                    {
                        "id": row[1],
                        "ordinal": int(row[2]),
                        "created": int(row[3] or 0) / 1000,
                        "role": parsed[0],
                        "text": parsed[1],
                    }
                )
        return result

    def _source_messages(self, row):
        """Old forks can reference a source absent from the message projection.
        Read only completed, user-facing messages from that exact source.
        """
        if not row["rollout_path"]:
            return []
        path = Path(row["rollout_path"])
        if not path.is_file():
            path = Path(str(path) + ".zst")
        result = []
        try:
            with (_zstd.open(path, "rb") if path.suffix == ".zst" else path.open("rb")) as f:
                for ix, line in enumerate(f):
                    obj = json.loads(line)
                    event = obj.get("payload", {})
                    if ix == 0 and event.get("id") != row["id"]:
                        return []
                    if obj.get("type") != "event_msg" or event.get("type") != "item_completed":
                        continue
                    item = event.get("item", {})
                    role = {"UserMessage": "user", "AgentMessage": "assistant"}.get(item.get("type"))
                    if not role or not item.get("id"):
                        continue
                    text = _text(item)
                    if text:
                        result.append({"ordinal": obj.get("ordinal", ix), "role": role,
                                       "id": item["id"], "text": text, "created": 0})
        except (OSError, ValueError):
            return []
        return result

    def _active_ids(self, ids):
        if not ids or not self.history_path.exists():
            return set()
        with closing(_connect(self.history_path)) as db:
            query = ("SELECT DISTINCT thread_id FROM thread_turns WHERE thread_id IN ("
                     + ",".join("?" for _ in ids)
                     + ") AND lower(status) IN ('running','in_progress','inprogress','pending','started','working')")
            return {r[0] for r in db.execute(query, list(ids))}

    @staticmethod
    def _fork_message(
        messages: list[dict[str, Any]],
        own: list[dict[str, Any]],
        exclusive: Any,
    ) -> tuple[dict[str, Any] | None, str]:
        if not messages:
            return None, "unknown"
        try:
            limit = int(exclusive) if exclusive is not None else None
        except (TypeError, ValueError):
            limit = None
        if limit is not None:
            candidates = [m for m in messages if m["ordinal"] < limit]
            return (candidates[-1], "exact") if candidates else (None, "unknown")
        # Older projections use local sequential item IDs. Two different
        # replies can get the exact same ID. Stop at the first real divergence.
        shared = None
        for original, copied in zip(messages, own):
            if any(original[k] != copied[k] for k in ("id", "role", "text")):
                break
            shared = original
        return (shared, "shared") if shared else (None, "unknown")

    def scan(self) -> list[dict[str, Any]]:
        rows, projects = self._rows()
        meta: dict[str, dict[str, Any]] = {}
        parent_of: dict[str, str] = {}
        for thread_id, row in rows.items():
            data = self._session_meta(thread_id, row["rollout_path"])
            meta[thread_id] = data
            parent = data.get("forked_from_id") or row["attached_thread_parent_id"]
            if parent and parent != thread_id:
                parent_of[thread_id] = str(parent)
        # A missing parent remains visible as a placeholder. Never invent an anchor.
        family = set(parent_of) | set(parent_of.values())
        # Include a non-interactive source only if a real desktop fork points
        # straight to it. Do not promote automatic agents to separate branches.
        absent = family - rows.keys()
        if absent:
            with closing(_connect(self.state_path)) as db:
                db.row_factory = sqlite3.Row
                for tid in absent:
                    source = db.execute("SELECT id,name,substr(title,1,180) AS title,source,rollout_path,"
                                        "created_at,updated_at,archived,cwd,project_id FROM threads "
                                        "WHERE id=?", (tid,)).fetchone()
                    if source:
                        rows[tid] = source
        active = self._active_ids(family)
        # Some legacy snapshots contain inherited unfinished turns indefinitely.
        active = {i for i in active if i in rows and rows[i]["updated_at"] > time.time() - 86400}
        versions = {i: (rows[i]["updated_at"], i in active) for i in family if i in rows}
        changed = [i for i in versions if i in active or self._versions.get(i) != versions[i]
                   or versions[i][0] >= time.time() - 90]
        self._messages_by_id.update(self._messages(changed))
        for tid in changed:
            if tid in absent and not self._messages_by_id.get(tid):
                self._messages_by_id[tid] = self._source_messages(rows[tid])
        self._versions = versions
        messages = self._messages_by_id
        out = []
        for thread_id in family:
            row = rows.get(thread_id)
            own = messages.get(thread_id, [])
            parent = parent_of.get(thread_id)
            exclusive = meta.get(thread_id, {}).get("forked_from_ordinal_exclusive")
            # Modern projections store only the new messages. Each ancestor is
            # capped by its OWN fork boundary, even if a grandchild forked later.
            combined = {}
            ancestor, limit, visited = parent, exclusive, {thread_id}
            while ancestor and ancestor not in visited:
                visited.add(ancestor)
                for msg in messages.get(ancestor, []):
                    if limit is None or msg["ordinal"] < limit:
                        combined.setdefault(msg["id"], msg)
                boundary = meta.get(ancestor, {}).get("forked_from_ordinal_exclusive")
                if boundary is None:
                    break
                limit = min(limit, boundary) if limit is not None else boundary
                ancestor = parent_of.get(ancestor)
            fork_context = sorted(combined.values(), key=lambda m: m["ordinal"])
            fork, fork_confidence = self._fork_message(fork_context, own, exclusive)
            branch_messages = own
            if fork_confidence == "shared":
                branch_messages = own[fork_context.index(fork) + 1:]
            elif fork_confidence == "exact":
                branch_messages = [m for m in own if not (
                    m["id"] in combined and combined[m["id"]]["role"] == m["role"]
                    and combined[m["id"]]["text"] == m["text"])]
            user_turns = [m["text"] for m in branch_messages if m["role"] == "user"]
            first = user_turns[0] if user_turns else ""
            last = user_turns[-1] if user_turns else ""
            answer = next((m["text"] for m in reversed(branch_messages) if m["role"] == "assistant"), "")
            if row is None:
                title, name = "原主线不可用", ""
                created = updated = 0
                archived = False
                project = ""
            else:
                title = row["title"] or ""
                name = row["name"] or ""
                created = int(row["created_at"] or 0)
                updated = int(row["updated_at"] or 0)
                archived = bool(row["archived"])
                project = self._project_name(row, projects)
            fork_turn = 0
            if fork:
                fork_turn = sum(m["role"] == "user" for m in fork_context if m["ordinal"] <= fork["ordinal"])
            out.append(
                {
                    "id": thread_id,
                    "parent": parent,
                    "missing": row is None,
                    "agentSource": bool(row and thread_id in absent),
                    "name": name,
                    "title": title,
                    "created": created,
                    "updated": updated,
                    "archived": archived,
                    "project": project,
                    "fork": fork["text"] if fork else "",
                    "forkRole": fork["role"] if fork else "",
                    "forkTurn": fork_turn,
                    "forkConfidence": fork_confidence if parent else "",
                    "first": first,
                    "last": last,
                    "answer": answer,
                    "count": len(user_turns),
                    "turns": user_turns,
                    "active": thread_id in active,
                    "isBranch": bool(parent),
                }
            )
        return sorted(out, key=lambda item: (item["created"], item["id"]))
