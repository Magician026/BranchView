import json
from contextlib import closing
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from reader import Reader


def _db(path: Path, schema: str, rows: list[tuple]):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(schema)
        table = schema.split("CREATE TABLE ")[1].split("(", 1)[0].strip()
        placeholders = ",".join("?" for _ in rows[0])
        db.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)


def _item(thread: str, ordinal: int, kind: str, text: str):
    if kind == "userMessage":
        payload = {"content": [{"type": "text", "text": text}]}
    else:
        payload = {"text": text}
    return thread, "turn", f"item-{thread}-{ordinal}", ordinal, ordinal * 1000, json.dumps(payload), kind


class ReaderTests(unittest.TestCase):
    def test_transcript_keeps_turn_ids_and_removes_copied_prefix_across_nested_forks(self):
        with TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            _db(
                tmp_path / "state_5.sqlite",
                """CREATE TABLE threads (
                  id TEXT PRIMARY KEY, rollout_path TEXT, name TEXT, title TEXT,
                  first_user_message TEXT, created_at INTEGER, updated_at INTEGER,
                  source TEXT, cwd TEXT, archived INTEGER, project_id TEXT,
                  attached_thread_parent_id TEXT
                ); CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT);""",
                [
                    ("root", "", "", "Root", "", 1, 9, "vscode", "/tmp", 0, None, None),
                    ("child", str(tmp_path / "child.jsonl"), "", "Child", "", 2, 8, "vscode", "/tmp", 0, None, None),
                    ("grand", str(tmp_path / "grand.jsonl"), "", "Grand", "", 3, 7, "vscode", "/tmp", 0, None, None),
                ],
            )
            (tmp_path / "child.jsonl").write_text(json.dumps({"payload": {
                "id": "child", "forked_from_id": "root", "forked_from_ordinal_exclusive": 3,
            }}) + "\n")
            (tmp_path / "grand.jsonl").write_text(json.dumps({"payload": {
                "id": "grand", "forked_from_id": "child", "forked_from_ordinal_exclusive": 5,
            }}) + "\n")
            history = tmp_path / "thread_history_1.sqlite"
            with closing(sqlite3.connect(history)) as db, db:
                db.executescript("""CREATE TABLE thread_items (
                  thread_id TEXT, turn_id TEXT, item_id TEXT, rollout_ordinal INTEGER,
                  created_at_ms INTEGER, item_json TEXT, item_type TEXT
                ); CREATE TABLE thread_turns (
                  thread_id TEXT, turn_id TEXT, status TEXT
                );""")
                def row(owner, turn, item, ordinal, kind, text):
                    payload = {"content": [{"type": "text", "text": text}]} if kind == "userMessage" else {"text": text}
                    return owner, turn, item, ordinal, ordinal * 1000, json.dumps(payload), kind
                root_items = [
                    row("root", "rt1", "u1", 1, "userMessage", "第一问"),
                    row("root", "rt1", "a1", 2, "agentMessage", "第一答"),
                    row("root", "rt2", "u2", 3, "userMessage", "第二问"),
                    row("root", "rt2", "a2", 4, "agentMessage", "第二答"),
                ]
                child_items = [
                    row("child", "rt1", "u1", 1, "userMessage", "第一问"),
                    row("child", "rt1", "a1", 2, "agentMessage", "第一答"),
                    row("child", "ct2", "u3", 3, "userMessage", "分支问题"),
                    row("child", "ct2", "a3", 4, "agentMessage", "分支回答"),
                ]
                grand_items = [
                    row("grand", "rt1", "u1", 1, "userMessage", "第一问"),
                    row("grand", "rt1", "a1", 2, "agentMessage", "第一答"),
                    row("grand", "ct2", "u3", 3, "userMessage", "分支问题"),
                    row("grand", "ct2", "a3", 4, "agentMessage", "分支回答"),
                    row("grand", "gt3", "u4", 5, "userMessage", "孙分支问题"),
                ]
                db.executemany("INSERT INTO thread_items VALUES (?,?,?,?,?,?,?)", root_items + child_items + grand_items)
                db.executemany("INSERT INTO thread_turns VALUES (?,?,?)", [
                    ("root", "rt1", "completed"), ("root", "rt2", "completed"),
                    ("child", "ct2", "completed"), ("grand", "gt3", "completed"),
                ])

            transcript = Reader(tmp_path).transcript("grand")
            self.assertEqual([item["text"] for item in transcript], ["第一问", "第一答", "分支问题", "分支回答", "孙分支问题"])
            self.assertEqual([item["owner"] for item in transcript], ["root", "root", "child", "child", "grand"])
            self.assertEqual([item["turnId"] for item in transcript], ["rt1", "rt1", "ct2", "ct2", "gt3"])
            self.assertEqual([item["status"] for item in transcript], ["completed"] * 5)
            self.assertEqual([item["inherited"] for item in transcript], [True, True, True, True, False])
            self.assertEqual(len({item["id"] for item in transcript}), len(transcript))

    def test_transcript_returns_empty_for_unknown_thread_and_legacy_turn_is_blank(self):
        with TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            _db(tmp_path / "state_5.sqlite", """CREATE TABLE threads (
              id TEXT PRIMARY KEY, rollout_path TEXT, name TEXT, title TEXT,
              first_user_message TEXT, created_at INTEGER, updated_at INTEGER,
              source TEXT, cwd TEXT, archived INTEGER, project_id TEXT,
              attached_thread_parent_id TEXT
            ); CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT);""", [
                ("root", "", "", "Root", "", 1, 2, "vscode", "/tmp", 0, None, None),
            ])
            history = tmp_path / "thread_history_1.sqlite"
            with closing(sqlite3.connect(history)) as db, db:
                db.executescript("""CREATE TABLE thread_items (
                  thread_id TEXT, turn_id TEXT, item_id TEXT, rollout_ordinal INTEGER,
                  created_at_ms INTEGER, item_json TEXT, item_type TEXT
                ); CREATE TABLE thread_turns (
                  thread_id TEXT, turn_id TEXT, status TEXT
                );""")
                db.execute("INSERT INTO thread_items VALUES (?,?,?,?,?,?,?)", ("root", "", "legacy-item", 1, 1000,
                    json.dumps({"content": [{"type": "text", "text": "旧记录"}]}), "userMessage"))
            reader = Reader(tmp_path)
            self.assertEqual(reader.transcript("missing"), [])
            self.assertEqual(reader.transcript("root")[0]["turnId"], "")

    def test_legacy_transcript_does_not_import_parent_post_fork_turns(self):
        with TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            _db(tmp_path / "state_5.sqlite", """CREATE TABLE threads (
              id TEXT PRIMARY KEY, rollout_path TEXT, name TEXT, title TEXT,
              first_user_message TEXT, created_at INTEGER, updated_at INTEGER,
              source TEXT, cwd TEXT, archived INTEGER, project_id TEXT,
              attached_thread_parent_id TEXT
            ); CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT);""", [
                ("root", "", "", "Root", "", 1, 8, "vscode", "/tmp", 0, None, None),
                ("old", str(tmp_path / "old.jsonl"), "", "Old", "", 2, 7, "vscode", "/tmp", 0, None, None),
            ])
            # No exclusive marker represents the old projection format.
            (tmp_path / "old.jsonl").write_text(json.dumps({"payload": {
                "id": "old", "forked_from_id": "root",
            }}) + "\n")
            history = tmp_path / "thread_history_1.sqlite"
            with closing(sqlite3.connect(history)) as db, db:
                db.executescript("""CREATE TABLE thread_items (
                  thread_id TEXT, turn_id TEXT, item_id TEXT, rollout_ordinal INTEGER,
                  created_at_ms INTEGER, item_json TEXT, item_type TEXT
                ); CREATE TABLE thread_turns (
                  thread_id TEXT, turn_id TEXT, status TEXT
                );""")
                def row(owner, turn, item, ordinal, kind, text):
                    payload = {"content": [{"type": "text", "text": text}]} if kind == "userMessage" else {"text": text}
                    return owner, turn, item, ordinal, ordinal * 1000, json.dumps(payload), kind
                root_items = [
                    row("root", "r1", "same", 1, "userMessage", "相同原话"),
                    row("root", "r1", "a1", 2, "agentMessage", "原始回答"),
                    row("root", "r2", "u2", 3, "userMessage", "父会话后来新增的问题"),
                    row("root", "r2", "a2", 4, "agentMessage", "父会话后来新增的回答"),
                ]
                old_items = [
                    row("old", "r1", "same", 1, "userMessage", "相同原话"),
                    row("old", "r1", "a1", 2, "agentMessage", "原始回答"),
                    row("old", "o2", "same-new-id", 3, "userMessage", "相同原话"),
                    row("old", "o2", "oa2", 4, "agentMessage", "分支自己的回答"),
                ]
                db.executemany("INSERT INTO thread_items VALUES (?,?,?,?,?,?,?)", root_items + old_items)
                db.executemany("INSERT INTO thread_turns VALUES (?,?,?)", [
                    ("root", "r1", "completed"), ("root", "r2", "completed"), ("old", "o2", "completed"),
                ])
            transcript = Reader(tmp_path).transcript("old")
            self.assertEqual([item["text"] for item in transcript], ["相同原话", "原始回答", "相同原话", "分支自己的回答"])
            self.assertEqual([item["owner"] for item in transcript], ["root", "root", "old", "old"])
            # Different IDs and positions mean repeated text is retained.
            self.assertEqual([item["id"] for item in transcript], [
                "root:r1:same", "root:r1:a1", "old:o2:same-new-id", "old:o2:oa2",
            ])
    def test_scan_uses_fork_marker_and_excludes_spawn_children(self):
        with TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            state = tmp_path / "state_5.sqlite"
            _db(
                state,
                """CREATE TABLE threads (
          id TEXT PRIMARY KEY, rollout_path TEXT, name TEXT, title TEXT,
          first_user_message TEXT, created_at INTEGER, updated_at INTEGER,
          source TEXT, cwd TEXT, archived INTEGER, project_id TEXT,
          attached_thread_parent_id TEXT
        ); CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT);""",
                [
                    ("parent", "", "", "Main", "", 1, 4, "vscode", "/tmp/proj", 0, None, None),
                    ("child", str(tmp_path / "child.jsonl"), "Summary", "Child", "", 2, 3, "vscode", "/tmp/proj", 0, None, None),
                    ("spawn", "", "", "Agent", "", 3, 4, "vscode", "/tmp/proj", 0, None, None),
                ],
            )
            (tmp_path / "child.jsonl").write_text(
                json.dumps({"payload": {"forked_from_id": "parent", "forked_from_ordinal_exclusive": 3}}) + "\n"
            )
            history = tmp_path / "thread_history_1.sqlite"
            _db(
                history,
                """CREATE TABLE thread_items (
          thread_id TEXT, turn_id TEXT, item_id TEXT, rollout_ordinal INTEGER,
          created_at_ms INTEGER, item_json TEXT, item_type TEXT
        ); CREATE TABLE thread_turns (
          thread_id TEXT, turn_id TEXT, status TEXT
        );""",
                [
                    _item("parent", 1, "userMessage", "原始问题"),
                    _item("parent", 2, "agentMessage", "共享回答"),
                    _item("parent", 3, "userMessage", "后续问题"),
                    _item("child", 1, "userMessage", "分支问题"),
                    _item("child", 2, "agentMessage", "分支回答"),
                    _item("spawn", 1, "userMessage", "不应显示"),
                ],
            )
            result = Reader(tmp_path).scan()
            self.assertEqual([row["id"] for row in result], ["parent", "child"])
            child = result[1]
            self.assertEqual(child["parent"], "parent")
            self.assertEqual(child["fork"], "共享回答")
            self.assertEqual(child["forkRole"], "assistant")
            self.assertEqual(child["first"], "分支问题")
            self.assertEqual(child["answer"], "分支回答")
            self.assertEqual(child["turns"], ["分支问题"])

    def test_shared_history_is_removed_before_branch_preview(self):
        with TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            _db(
                tmp_path / "state_5.sqlite",
                """CREATE TABLE threads (
          id TEXT PRIMARY KEY, rollout_path TEXT, name TEXT, title TEXT,
          first_user_message TEXT, created_at INTEGER, updated_at INTEGER,
          source TEXT, cwd TEXT, archived INTEGER, project_id TEXT,
          attached_thread_parent_id TEXT
        ); CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT);""",
                [
                    ("parent", "", "", "Main", "", 1, 4, "vscode", "/tmp/proj", 0, None, None),
                    ("child", str(tmp_path / "child.jsonl"), "", "Child", "", 2, 3, "vscode", "/tmp/proj", 0, None, None),
                ],
            )
            (tmp_path / "child.jsonl").write_text(
                json.dumps({"payload": {"forked_from_id": "parent"}}) + "\n"
            )
            history = tmp_path / "thread_history_1.sqlite"
            with closing(sqlite3.connect(history)) as db, db:
                db.executescript(
                    """CREATE TABLE thread_items (
                      thread_id TEXT, turn_id TEXT, item_id TEXT, rollout_ordinal INTEGER,
                      created_at_ms INTEGER, item_json TEXT, item_type TEXT
                    ); CREATE TABLE thread_turns (
                      thread_id TEXT, turn_id TEXT, status TEXT
                    );"""
                )
                shared_user = _item("parent", 1, "userMessage", "旧问题")
                shared_answer = _item("parent", 2, "agentMessage", "旧回答")
                rows = [shared_user, shared_answer]
                rows += [
                    ("child", shared_user[3], shared_user[2], shared_user[3], shared_user[4], shared_user[5], shared_user[6]),
                    ("child", shared_answer[3], shared_answer[2], shared_answer[3], shared_answer[4], shared_answer[5], shared_answer[6]),
                    _item("child", 3, "userMessage", "新问题"),
                    _item("child", 4, "agentMessage", "新回答"),
                ]
                db.executemany("INSERT INTO thread_items VALUES (?,?,?,?,?,?,?)", rows)
            child = next(row for row in Reader(tmp_path).scan() if row["id"] == "child")
            self.assertEqual(child["forkConfidence"], "shared")
            self.assertEqual(child["count"], 1)
            self.assertEqual(child["first"], "新问题")
            self.assertEqual(child["answer"], "新回答")


    def test_legacy_ids_are_not_globally_unique(self):
        def msg(n,role,text):
            return dict(id="item-"+str(n), role=role, ordinal=n, text=text)
        history = [msg(1,"user","比较两组结果"), msg(2,"assistant","采用同一指标。")]
        parent = history + [msg(3,"user","核对 A"), msg(4,"assistant","A 的结论")]
        branch = history + [msg(3,"user","核对 B"), msg(4,"assistant","B 的结论")]
        anchor, method = Reader._fork_message(parent,branch,None)
        self.assertEqual(method,"shared")
        self.assertEqual(anchor["text"],"采用同一指标。")

    def test_projects_use_active_sidebar_assignments_and_specific_roots(self):
        with TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            _db(
                tmp_path / "state_5.sqlite",
                """CREATE TABLE threads (
                  id TEXT PRIMARY KEY, rollout_path TEXT, name TEXT, title TEXT,
                  first_user_message TEXT, created_at INTEGER, updated_at INTEGER,
                  source TEXT, cwd TEXT, archived INTEGER, project_id TEXT,
                  attached_thread_parent_id TEXT
                ); CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT, position INTEGER);
                CREATE TABLE project_roots (project_id TEXT, position INTEGER, path TEXT);""",
                [
                    ("parent", "", "", "Parent", "", 1, 4, "vscode", "/workspace/a/sub", 0, None, None),
                    ("child", str(tmp_path / "child.jsonl"), "", "Child", "", 2, 3, "vscode", "/workspace/a/sub", 0, None, None),
                    ("solo", "", "", "Solo", "", 3, 4, "vscode", "/workspace/other", 0, None, None),
                ],
            )
            with closing(sqlite3.connect(tmp_path / "state_5.sqlite")) as db, db:
                db.executemany("INSERT INTO projects VALUES (?,?,?)", [("server-a", "Alpha", 1), ("server-b", "Beta", 2)])
                db.executemany("INSERT INTO project_roots VALUES (?,?,?)", [("server-a", 0, "/workspace/a"), ("server-b", 0, "/workspace")])
            (tmp_path / "child.jsonl").write_text(json.dumps({"payload": {"forked_from_id": "parent"}}) + "\n")
            with closing(sqlite3.connect(tmp_path / ".codex-global-state.sqlite")) as db, db:
                db.execute("CREATE TABLE settings (scope TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY(scope,key))")
                db.execute("INSERT INTO settings VALUES (?,?,?)", ("global", "app-server-project-id-by-legacy-project-id-by-host", json.dumps({"local": {"old-beta": "server-b"}})))
                db.execute("INSERT INTO settings VALUES (?,?,?)", ("global", "thread-project-assignments", json.dumps({"child": {"projectKind": "local", "projectId": "old-beta"}})))
            rows = {row["id"]: row for row in Reader(tmp_path).scan(include_standalone=True)}
            self.assertEqual((rows["parent"]["project"], rows["parent"]["projectId"], rows["parent"]["projectPosition"]), ("Alpha", "server-a", 1))
            self.assertEqual((rows["child"]["project"], rows["child"]["projectId"]), ("Beta", "server-b"))
            self.assertEqual(rows["solo"]["projectId"], "server-b")
            with closing(sqlite3.connect(tmp_path / ".codex-global-state.sqlite")) as db, db:
                db.execute("UPDATE settings SET value=? WHERE key=?", (
                    json.dumps({"local:" + str(tmp_path.resolve()): {"old-beta": "server-b"}}),
                    "app-server-project-id-by-legacy-project-id-by-host"))
                db.executemany("INSERT INTO settings VALUES ('global',?,?)", [
                    ("pinned-project-ids", '["old-beta"]'),
                    ("projectless-thread-ids", '["solo"]'),
                    ("project-order", '["server-a","old-beta"]')])
            updated = {r["id"]:r for r in Reader(tmp_path).scan(True)}
            self.assertEqual(updated["child"]["projectPosition"], 1)
            self.assertEqual(updated["parent"]["projectPosition"], 2)
            self.assertEqual(updated["solo"]["projectId"], "")
            with closing(sqlite3.connect(tmp_path / "state_5.sqlite")) as db, db:
                db.execute("UPDATE threads SET archived=1 WHERE id in ('solo', 'child')")
            self.assertEqual({r["id"] for r in Reader(tmp_path).scan(True)}, {"parent","child"})

    def test_default_scan_omits_standalone_conversations(self):
        with TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            _db(tmp_path / "state_5.sqlite", """CREATE TABLE threads (
              id TEXT PRIMARY KEY, rollout_path TEXT, name TEXT, title TEXT,
              first_user_message TEXT, created_at INTEGER, updated_at INTEGER,
              source TEXT, cwd TEXT, archived INTEGER, project_id TEXT,
              attached_thread_parent_id TEXT
            ); CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT);""", [
                ("solo", "", "", "Solo", "", 1, 2, "vscode", "/tmp", 0, None, None),
            ])
            self.assertEqual(Reader(tmp_path).scan(), [])
            self.assertEqual([row["id"] for row in Reader(tmp_path).scan(include_standalone=True)], ["solo"])
