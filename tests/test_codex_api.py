import unittest
from pathlib import Path
from unittest.mock import patch


import codex_api


def response(name, thread_id="t-1", **extra):
    return {"result": {"thread": {"id": thread_id, "name": name, **extra}}}


class FakeSession:
    replies = []
    calls = []

    def __init__(self, home, timeout):
        self.home = home
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def call(self, method, params):
        self.calls.append((method, params))
        return self.replies.pop(0)


class RenameTests(unittest.TestCase):
    def test_renames_after_matching_check_and_verifies(self):
        FakeSession.calls = []
        FakeSession.replies = [response("旧标题"), {"result": {}}, response("新标题")]
        with patch.object(codex_api, "_AppServer", FakeSession):
            result = codex_api.rename("t-1", "旧标题", "新标题", home=Path("work/rename-test"))

        self.assertEqual(result, "新标题")
        self.assertEqual([item[0] for item in FakeSession.calls], ["thread/read", "thread/name/set", "thread/read"])
        self.assertEqual(FakeSession.calls[1][1], {"threadId": "t-1", "name": "新标题"})

    def test_untitled_thread_uses_empty_expected_value(self):
        FakeSession.calls = []
        FakeSession.replies = [response(None), {"result": {}}, response("标题")]
        with patch.object(codex_api, "_AppServer", FakeSession):
            self.assertEqual(codex_api.rename("t-1", "", "标题"), "标题")

    def test_user_rename_wins_race_and_set_is_not_called(self):
        FakeSession.calls = []
        FakeSession.replies = [response("用户刚改的标题")]
        with patch.object(codex_api, "_AppServer", FakeSession):
            with self.assertRaises(codex_api.TitleChanged):
                codex_api.rename("t-1", "自动标题", "新标题")
        self.assertEqual(len(FakeSession.calls), 1)

    def test_verification_failure_is_reported(self):
        FakeSession.calls = []
        FakeSession.replies = [response("旧标题"), {"result": {}}, response("另一个标题")]
        with patch.object(codex_api, "_AppServer", FakeSession):
            with self.assertRaises(codex_api.RenameVerificationError):
                codex_api.rename("t-1", "旧标题", "新标题")

    def test_deep_link(self):
        self.assertEqual(codex_api.thread_url("01abc"), "codex://threads/01abc")


class ForkTests(unittest.TestCase):
    def test_rejected_turn_never_falls_back_to_latest(self):
        from unittest.mock import MagicMock
        mock = MagicMock()
        mock.call.side_effect = [response("主线","source"),codex_api.CodexRpcError("turn not found")]
        with patch.object(codex_api, "_AppServer") as api:
            api.return_value.__enter__.return_value = mock
            with self.assertRaises(codex_api.CodexRpcError):
                codex_api.fork_thread("source","主线 (2)",last_turn_id="earlier")
        self.assertEqual(mock.call.call_count,2)
        method, params = mock.call.call_args.args
        self.assertEqual(method,"thread/fork")
        self.assertEqual(params["lastTurnId"],"earlier")
        self.assertNotIn("beforeTurnId",params)

    def test_source_id_mismatch_aborts_before_fork(self):
        FakeSession.calls = []
        FakeSession.replies = [response("主线", "other")]
        with patch.object(codex_api, "_AppServer", FakeSession):
            with self.assertRaises(codex_api.ForkVerificationError):
                codex_api.fork_thread("parent", "新标题")
        self.assertEqual([method for method, _ in FakeSession.calls], ["thread/read"])

    def test_child_id_or_parent_mismatch_never_writes_title(self):
        FakeSession.calls = []
        FakeSession.replies = [
            response("主线", "parent"), response("主线", "child"),
            response("主线", "other", forkedFromId="parent"),
        ]
        with patch.object(codex_api, "_AppServer", FakeSession):
            with self.assertRaises(codex_api.ForkVerificationError):
                codex_api.fork_thread("parent", "新标题")
        self.assertNotIn("thread/name/set", [method for method, _ in FakeSession.calls])

    def test_verified_parent_mismatch_never_writes_title(self):
        FakeSession.calls = []
        FakeSession.replies = [
            response("主线", "parent"), response("主线", "child"),
            response("主线", "child", forkedFromId="other"),
        ]
        with patch.object(codex_api, "_AppServer", FakeSession):
            with self.assertRaises(codex_api.ForkVerificationError):
                codex_api.fork_thread("parent", "新标题")
        self.assertNotIn("thread/name/set", [method for method, _ in FakeSession.calls])

    def test_source_project_is_used_when_fork_does_not_inherit_it(self):
        FakeSession.calls = []
        FakeSession.replies = [
            response("主线", "parent", projectId="project-source"),
            response("主线", "child"),
            response("主线", "child", forkedFromId="parent"),
            {"result": {}}, response("新标题", "child"),
            response("新标题", "child"),
            response("新标题", "child", projectId="project-source"),
        ]
        with patch.object(codex_api, "_AppServer", FakeSession):
            result = codex_api.fork_thread("parent", "新标题", "project-other")
        self.assertEqual(result["warning"], "")
        update = next(params for method, params in FakeSession.calls
                      if method == "thread/metadata/update")
        self.assertEqual(update["projectId"], "project-source")

    def test_forks_once_and_names_inherited_child(self):
        FakeSession.calls = []
        FakeSession.replies = [
            response("主线", "parent", projectId="project-1"),
            response("主线", "child", projectId="project-1"),
            response("主线", "child", projectId="project-1", forkedFromId="parent"),
            {"result": {}},
            response("主题 · 核对指标", "child", projectId="project-1", forkedFromId="parent"),
        ]
        with patch.object(codex_api, "_AppServer", FakeSession):
            result = codex_api.fork_thread("parent", "主题 · 核对指标")

        self.assertEqual(result, {"id": "child", "numbered": True, "warning": ""})
        self.assertEqual([method for method, _ in FakeSession.calls], [
            "thread/read", "thread/fork", "thread/read", "thread/name/set", "thread/read",
        ])
        self.assertEqual(FakeSession.calls[1][1], {
            "threadId": "parent", "deferGoalContinuation": True,
            "ephemeral": False, "excludeTurns": True, "attachToSource": False,
        })

    def test_existing_child_title_is_preserved(self):
        FakeSession.calls = []
        FakeSession.replies = [
            response("主线", "parent"), response("手动标题", "child"),
            response("手动标题", "child", forkedFromId="parent"),
        ]
        with patch.object(codex_api, "_AppServer", FakeSession):
            result = codex_api.fork_thread("parent", "自动标题")
        self.assertEqual(result["id"], "child")
        self.assertFalse(result["numbered"])
        self.assertIn("保留原标题", result["warning"])
        self.assertNotIn("thread/name/set", [method for method, _ in FakeSession.calls])

    def test_assigns_missing_project_after_fork(self):
        FakeSession.calls = []
        FakeSession.replies = [
            response("主线", "parent"), response("主线", "child"),
            response("主线", "child", forkedFromId="parent"),
            {"result": {}}, response("新标题", "child", projectId="project-7"),
            response("新标题", "child", projectId="project-7"),
            response("新标题", "child", projectId="project-7"),
        ]
        with patch.object(codex_api, "_AppServer", FakeSession):
            result = codex_api.fork_thread("parent", "新标题", "project-7")
        self.assertTrue(result["numbered"])
        self.assertEqual(result["warning"], "")
        methods = [method for method, _ in FakeSession.calls]
        self.assertIn("thread/metadata/update", methods)
        update = next(params for method, params in FakeSession.calls
                      if method == "thread/metadata/update")
        self.assertEqual(update, {"threadId": "child", "projectId": "project-7"})


if __name__ == "__main__":
    unittest.main()
