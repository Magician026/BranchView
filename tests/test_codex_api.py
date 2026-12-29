import unittest
from pathlib import Path
from unittest.mock import patch


import codex_api


def response(name):
    return {"result": {"thread": {"id": "t-1", "name": name}}}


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


if __name__ == "__main__":
    unittest.main()
