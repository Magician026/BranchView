"""Read Codex desktop conversation forks from the local, read-only index.

Codex keeps the authoritative fork marker in each rollout's ``session_meta``
record.  The SQLite state database is used for the cheap index query and the
history projection supplies the messages needed for the branch preview.
"""

from __future__ import annotations

import json
import os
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

    def _global_projects(self) -> tuple[dict[str, dict[str, Any]], dict[str, str], dict[str, dict[str, str]], set[str], list[str], list[str]]:
        """Read the desktop sidebar's project assignment cache, if present.

        ``state_5.sqlite`` contains the current app-server IDs while the
        desktop cache still stores the older ``local-*`` IDs.  The migration
        map is therefore part of the read path.  This file is optional and is
        treated as untrusted input because older desktop versions wrote a
        partial or malformed JSON file during upgrades.
        """
        data: dict[str, Any] = {}
        active_state = self.home / ".codex-global-state.sqlite"
        try:
            with closing(_connect(active_state)) as db:
                keys = ("local-projects", "app-server-project-id-by-legacy-project-id-by-host",
                        "thread-project-assignments", "projectless-thread-ids", "project-order",
                        "pinned-project-ids")
                for key in keys:
                    item = db.execute("SELECT value FROM settings WHERE scope='global' AND key=?", (key,)).fetchone()
                    if item:
                        try:
                            data[key] = json.loads(item[0])
                        except (TypeError, ValueError):
                            pass
        except (OSError, sqlite3.Error):
            pass
        if not data:
            path = self.home / ".codex-global-state.json"
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, TypeError, ValueError):
                return {}, {}, {}, set(), [], []
        if not isinstance(data, dict):
            return {}, {}, {}, set(), [], []
        local = data.get("local-projects")
        local = local if isinstance(local, dict) else {}
        migration = data.get("app-server-project-id-by-legacy-project-id-by-host")
        if isinstance(migration, dict):
            host_key = "local:" + str(self.home.resolve())
            migration = migration.get(host_key, migration.get("local", {}))
            if not isinstance(migration, dict):
                migration = {}
        else:
            migration = {}
        assignments = data.get("thread-project-assignments")
        assignments = assignments if isinstance(assignments, dict) else {}
        clean_assignments: dict[str, dict[str, str]] = {}
        for thread_id, value in assignments.items():
            if not isinstance(thread_id, str) or not isinstance(value, dict):
                continue
            kind, project_id = value.get("projectKind"), value.get("projectId")
            if isinstance(kind, str) and isinstance(project_id, str):
                clean_assignments[thread_id] = {"projectKind": kind, "projectId": project_id}
        projectless = data.get("projectless-thread-ids")
        projectless = {x for x in projectless if isinstance(x, str)} if isinstance(projectless, list) else set()
        order = data.get("project-order")
        order = [x for x in order if isinstance(x, str)] if isinstance(order, list) else []
        pinned = data.get("pinned-project-ids")
        pinned = [x for x in pinned if isinstance(x, str)] if isinstance(pinned, list) else []
        return local, {str(k): str(v) for k, v in migration.items()
                       if isinstance(k, str) and isinstance(v, str)}, clean_assignments, projectless, order, pinned

    def _rows(self) -> tuple[dict[str, sqlite3.Row], dict[str, dict[str, Any]], dict[str, str], dict[str, dict[str, str]], set[str]]:
        with closing(_connect(self.state_path)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT id, source, rollout_path, name, substr(title,1,180) AS title, created_at, updated_at, "
                "archived, attached_thread_parent_id, cwd, project_id FROM threads "
                """WHERE source IN ('cli','vscode','{"custom":"atlas"}','{"custom":"chatgpt"}')"""
            ).fetchall()
            project_columns = {row[1] for row in db.execute("PRAGMA table_info(projects)")}
            position = ", position" if "position" in project_columns else ", NULL AS position"
            projects = {
                row["id"]: {"name": row["name"], "position": row["position"], "roots": []}
                for row in db.execute("SELECT id, name" + position + " FROM projects")
            }
            if {"project_id", "path"} <= {row[1] for row in db.execute("PRAGMA table_info(project_roots)")}:
                for project_id, path in db.execute("SELECT project_id, path FROM project_roots"):
                    if project_id in projects and isinstance(path, str):
                        projects[project_id]["roots"].append(path)
        local, migration, assignments, projectless, order, pinned = self._global_projects()
        # Only current SQLite IDs are authoritative.  An old local project
        # which disappeared during migration must not reappear as a duplicate.
        migration = {legacy: current for legacy, current in migration.items() if current in projects}
        # Preserve sidebar names and roots for currently migrated projects.
        for legacy_id, value in local.items():
            if not isinstance(value, dict):
                continue
            current_id = migration.get(legacy_id, legacy_id)
            if current_id in projects and not projects[current_id].get("roots") and isinstance(value.get("rootPaths"), list):
                projects[current_id]["roots"] = [x for x in value["rootPaths"] if isinstance(x, str)]
        canonical_order = []
        for legacy_id in pinned + order:
            current_id = migration.get(legacy_id, legacy_id)
            if current_id in projects and current_id not in canonical_order:
                canonical_order.append(current_id)
        remaining = sorted((x for x in projects if x not in canonical_order),
                           key=lambda x: (projects[x].get("position") is None,
                                          projects[x].get("position") if projects[x].get("position") is not None else 10**9, x))
        for index, project_id in enumerate(canonical_order + remaining, 1):
            projects[project_id]["position"] = index
        return {row["id"]: row for row in rows}, projects, migration, assignments, projectless

    @staticmethod
    def _path_matches(cwd: Any, root: Any) -> bool:
        if not isinstance(cwd, str) or not isinstance(root, str) or not cwd or not root:
            return False
        try:
            cwd_path, root_path = os.path.normpath(cwd), os.path.normpath(root)
            return os.path.commonpath((cwd_path, root_path)) == root_path
        except (OSError, ValueError):
            return False

    @classmethod
    def _project_for(cls, row, projects, migration, assignments, projectless):
        """Return the Codex project metadata without exposing its filesystem root."""
        thread_id = row["id"]
        unassigned = ("", "", 10**9)
        explicit = assignments.get(thread_id, {})
        if not row["project_id"] and (thread_id in projectless or explicit.get("projectKind", "local") != "local"):
            return unassigned
        project_id = row["project_id"] or explicit.get("projectId")
        if project_id:
            project_id = migration.get(project_id, project_id)
            if project_id not in projects:
                return unassigned
        else:
            candidates = []
            for candidate_id, info in projects.items():
                roots = info.get("roots", [])
                matching = [root for root in roots if cls._path_matches(row["cwd"], root)]
                if matching:
                    candidates.append((max(len(os.path.normpath(x)) for x in matching), info.get("position"), candidate_id))
            if not candidates:
                return unassigned
            project_id = min(candidates, key=lambda item: (-item[0], item[1]))[2]
        info = projects[project_id]
        return str(info.get("name") or ""), str(project_id), info["position"]

    def _messages(self, thread_ids: Iterable[str]) -> dict[str, list[dict[str, Any]]]:
        ids = list(dict.fromkeys(thread_ids))
        result: dict[str, list[dict[str, Any]]] = {key: [] for key in ids}
        if not ids or not self.history_path.is_file():
            return result
        placeholders = ",".join("?" for _ in ids)
        query = (
            "SELECT i.thread_id, i.turn_id, i.item_id, i.rollout_ordinal, i.created_at_ms, "
            "i.item_type, i.item_json, COALESCE(t.status, '') AS turn_status "
            f"FROM thread_items i LEFT JOIN thread_turns t "
            "ON t.thread_id=i.thread_id AND t.turn_id=i.turn_id "
            f"WHERE i.thread_id IN ({placeholders}) "
            "AND item_type IN ('userMessage', 'agentMessage') "
            "ORDER BY i.thread_id, i.rollout_ordinal"
        )
        with closing(_connect(self.history_path)) as db:
            for row in db.execute(query, ids):
                parsed = _message(row[5], row[6])
                if parsed is None or not parsed[1]:
                    continue
                result[row[0]].append(
                    {
                        "id": row[2],
                        "turnId": row[1] or "",
                        "status": row[7] or "",
                        "ordinal": int(row[3]),
                        "created": int(row[4] or 0) / 1000,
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
                                       "id": item["id"], "turnId": event.get("turn_id", event.get("turnId", "")) or "",
                                       "status": "", "text": text, "created": 0})
        except (OSError, ValueError):
            return []
        return result

    @staticmethod
    def _message_key(message: dict[str, Any]) -> tuple[str, str, str]:
        """Identity used for positional shared-prefix checks in old forks."""
        return (str(message.get("id", "")), str(message.get("role", "")),
                str(message.get("text", "")))

    def _chain_row(self, thread_id: str) -> sqlite3.Row | None:
        """Read one chain member, including a source agent omitted by _rows."""
        if not self.state_path.is_file():
            return None
        with closing(_connect(self.state_path)) as db:
            db.row_factory = sqlite3.Row
            return db.execute(
                "SELECT id, rollout_path, attached_thread_parent_id FROM threads WHERE id=?",
                (thread_id,),
            ).fetchone()

    def transcript(self, thread_id: str) -> list[dict[str, Any]]:
        """Return the complete visible conversation ending at ``thread_id``.

        A fork's inherited messages keep the owner and turn ID of the source
        record. Newer projections store only the suffix, while older ones may
        copy the shared prefix into the child. The identity check handles both
        shapes without making a second copy visible to the UI.
        """
        if not isinstance(thread_id, str) or not thread_id.strip():
            return []
        target = thread_id.strip()
        chain: list[str] = []
        chain_rows: dict[str, sqlite3.Row] = {}
        meta: dict[str, dict[str, Any]] = {}
        seen: set[str] = set()
        current: str | None = target
        while current and current not in seen:
            seen.add(current)
            row = self._chain_row(current)
            if row is None:
                break
            chain.append(current)
            chain_rows[current] = row
            marker = self._session_meta(current, row["rollout_path"])
            meta[current] = marker
            parent = marker.get("forked_from_id") or row["attached_thread_parent_id"]
            current = str(parent) if parent and parent != current else None
        if not chain or chain[0] != target:
            return []
        chain.reverse()
        messages = self._messages(chain)
        for current in chain:
            if not messages.get(current):
                messages[current] = self._source_messages(chain_rows[current])

        # Keep ordinal and owner internally while composing the visible list.
        visible: list[dict[str, Any]] = []
        for index, owner in enumerate(chain):
            segment = messages.get(owner, [])
            if index == 0:
                visible = [dict(item, owner=owner) for item in segment]
                continue

            child = owner
            exclusive = meta.get(child, {}).get("forked_from_ordinal_exclusive")
            parent_visible = visible
            if exclusive is not None:
                try:
                    parent_visible = [item for item in visible if item["ordinal"] < int(exclusive)]
                except (TypeError, ValueError):
                    pass
                # Modern projections contain the suffix. Old projections may
                # still copy the prefix, so remove only a positional prefix.
                copied = 0
                while copied < len(segment) and copied < len(parent_visible):
                    if self._message_key(segment[copied]) != self._message_key(parent_visible[copied]):
                        break
                    copied += 1
                segment = segment[copied:]
                visible = parent_visible + [dict(item, owner=owner) for item in segment]
            else:
                # Legacy records have no fork ordinal. Keep only the prefix
                # that both records prove they share. This avoids importing
                # later unrelated parent turns into the branch transcript.
                shared = 0
                while shared < len(segment) and shared < len(parent_visible):
                    if self._message_key(segment[shared]) != self._message_key(parent_visible[shared]):
                        break
                    shared += 1
                segment = segment[shared:]
                visible = parent_visible[:shared] + [dict(item, owner=owner) for item in segment]

        result = []
        for item in visible:
            turn_id = item.get("turnId", "") or ""
            item_id = item.get("id", "") or str(item.get("ordinal", ""))
            result.append({
                "id": f"{item['owner']}:{turn_id}:{item_id}",
                "turnId": turn_id,
                "owner": item["owner"],
                "role": item["role"],
                "text": item["text"],
                "status": item.get("status", "") or "",
                "inherited": item["owner"] != target,
            })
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

    def scan(self, include_standalone: bool = False) -> list[dict[str, Any]]:
        rows, projects, migration, assignments, projectless = self._rows()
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
        if include_standalone:
            family.update(thread_id for thread_id, row in rows.items() if not row["archived"])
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
                project_id = ""
                project_position = 10**9
            else:
                title = row["title"] or ""
                name = row["name"] or ""
                created = int(row["created_at"] or 0)
                updated = int(row["updated_at"] or 0)
                archived = bool(row["archived"])
                project, project_id, project_position = self._project_for(
                    row, projects, migration, assignments, projectless
                )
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
                    "projectId": project_id,
                    "projectPosition": project_position,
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
