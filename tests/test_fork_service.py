"""Service-level guards and an opt-in offline app-server smoke test."""
import os
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import codex_api
from server import BranchService, status


class ForkServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.service = BranchService(self.home, self.home / "store")
        self.parent = str(uuid.uuid4())
        self.child = str(uuid.uuid4())
        self.row = dict(id=self.parent, parent=None, title="演示", name="演示", active=False,
                        missing=False, archived=False, projectId="project-a")
        self.service.rows[self.parent] = self.row

    def test_running_archived_missing_are_blocked_before_fork(self):
        with patch.object(self.service,"refresh"), patch.object(codex_api,"fork_thread") as create:
            for flag in ("active", "archived", "missing"):
                with self.subTest(flag=flag), patch.dict(self.row, {flag: True}):
                    with self.assertRaises(ValueError):
                        self.service.handle("fork", {"id":self.parent})
            create.assert_not_called()

    def test_open_failure_retains_new_id_and_receipt(self):
        self.service.history = {self.child: [(11.25,"演示 (2)")]}
        result = dict(id=self.child, numbered=True, warning="")
        with patch.object(self.service,"refresh"), patch.object(self.service,"snapshot",return_value={}), \
             patch.object(codex_api,"fork_thread",return_value=result) as create, \
             patch("server.subprocess.run", side_effect=subprocess.SubprocessError()) as opener:
            reply = self.service.handle("fork", {"id":self.parent})
            create.assert_called_once_with(self.parent,"演示 (2)","project-a",home=self.home)
            self.assertEqual(opener.call_args.args[0],["/usr/bin/open", "codex://threads/"+self.child])
            self.assertFalse(reply["opened"])
            self.assertEqual(reply["id"],self.child)
            self.assertIn("未能打开",reply["warning"])
        receipt = BranchService(self.home,self.home/"store").state["forkDefaults"][self.child]
        child = dict(self.row,id=self.child,parent=self.parent,name="演示 (2)",count=1,
                     updated=25,created=11,forkConfidence="exact")
        self.assertEqual(status(child,self.service.history,None,60,receipt),"default")
        # Even changing a title back to its automatic number is a manual edit.
        self.service.history[self.child] += [(30,"新名字"),(45,"演示 (2)")]
        self.assertEqual(status(child,self.service.history,None,60,receipt),"keep")

    def test_unverified_fork_is_never_repeated_or_opened(self):
        with patch.object(self.service,"refresh"), patch.object(self.service,"open_thread") as opener, \
             patch.object(codex_api,"fork_thread",side_effect=codex_api.CodexApiError()) as create:
            with self.assertRaisesRegex(ValueError,"避免重复创建"):
                self.service.handle("fork", {"id":self.parent})
            self.assertEqual(create.call_count,1)
            opener.assert_not_called()

    def test_quote_validates_source_turn_and_unicode_before_fork(self):
        text = "路线 🧭 先走到桥边，再穿过公园。"
        quote = "先走到桥边"
        msg = dict(id="message",owner=self.parent,turnId="turn-a",role="assistant",
                   text=text,status="completed",inherited=False)
        selection = dict(owner=self.parent,turnId="turn-a",turn=1,messageId="message",
                         start=text.index(quote),quote=quote)
        result = dict(id=self.child,numbered=False,warning="")
        with patch.object(self.service.reader,"transcript",return_value=[msg]), \
             patch.object(self.service,"refresh"),patch.object(self.service,"snapshot",return_value={}), \
             patch.object(self.service,"open_thread") as opener, \
             patch.object(codex_api,"fork_thread",return_value=result) as create:
            for invalid in ({}, {"owner":"unrelated"}, {"start":0}, {"turnId":"other"},
                            {"turn":3}, {"quote":"错误引用"}, {"messageId":"stale"}):
                choice = dict(selection, **invalid) if invalid else None
                with self.assertRaises(ValueError):
                    self.service.handle("forkAt",{"id":self.parent,"selection":choice})
            with patch.dict(msg,{"status":"inProgress"}):
                with self.assertRaises(ValueError):
                    self.service.handle("forkAt",{"id":self.parent,"selection":selection})
            create.assert_not_called()
            result = self.service.handle("forkAt",{"id":self.parent,"selection":selection})
            self.assertEqual(result["draft"],quote)
            create.assert_called_once_with(self.parent,"演示 (2)","project-a",
                                           home=self.home,last_turn_id="turn-a")
            opener.assert_not_called()
        self.assertNotIn(quote,self.service.path.read_text())
        restarted = BranchService(self.home,self.home/"store")
        child = {"id":self.child,"parent":self.parent}
        with patch.object(restarted.reader,"transcript",return_value=[msg]):
            restarted.restore_anchors({self.child:child})
        self.assertEqual((child["quote"],child["quoteTurn"]),(quote,1))

    def test_inherited_quote_uses_original_owner(self):
        source = str(uuid.uuid4())
        self.service.rows[source] = dict(self.row,id=source,parent=self.parent)
        item = dict(id="item",owner=self.parent,turnId="turn",role="user",
                    text="第一句",status="completed",inherited=True)
        choice = dict(messageId="item",owner=self.parent,turnId="turn",turn=1,start=0,quote="第一句")
        with patch.object(self.service.reader,"transcript",return_value=[item]), \
             patch.object(self.service,"refresh"),patch.object(self.service,"snapshot",return_value={}), \
             patch.object(codex_api,"fork_thread",return_value=dict(id=self.child,numbered=False)) as create:
            self.service.handle("forkAt",{"id":source,"selection":choice})
            self.assertEqual(create.call_args.args[0],self.parent)
            self.assertEqual(create.call_args.kwargs["last_turn_id"],"turn")


@unittest.skipUnless(os.environ.get("BRANCHVIEW_FORK_TEST")=="1", "需要本机 Codex CLI")
class OfflineForkTests(unittest.TestCase):
    def test_persistent_fork_and_nested_fork(self):
        # Fresh CODEX_HOME. No user thread, model turn, deep link or credential.
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            home = folder/"codex"
            cwd = folder/"demo"
            home.mkdir()
            cwd.mkdir()
            with codex_api._AppServer(home,30) as api:
                project = api.call("project/create", {
                    "idempotencyKey": str(uuid.uuid4()), "name":"演示项目",
                    "roots":[{"path":str(cwd)}]})["result"]["project"]["id"]
                parent = api.call("thread/start", {
                    "cwd":str(cwd), "projectId":project, "ephemeral":False,
                    "sandbox":"read-only","useSearchMcp":False})["result"]["thread"]["id"]
                api.call("thread/inject_items", {"threadId":parent, "items":[
                    {"type":"message","role":"user","content":[{"type":"input_text","text":"合成的测试问题"}]}
                ]})
                api.call("thread/name/set",{"threadId":parent,"name":"测试会话"})
                api.call("thread/metadata/update",{"threadId":parent,"projectId":""})
            source = parent
            for expected in ("测试会话 (2)", "测试会话 (3)"):
                app = BranchService(home,folder/"store")
                app.refresh()
                self.assertEqual(app.rows[source]["projectId"],project)
                with patch.object(app,"open_thread") as opener:
                    result = app.handle("fork",{"id":source})
                    child = result["id"]
                    opener.assert_called_once_with(child)
                self.assertFalse(result["warning"], result["warning"])
                row = next(r for r in result["snapshot"]["rows"] if r["id"]==child)
                self.assertEqual((row["title"],row["parent"],row["status"]),(expected,source,"waiting"))
                with codex_api._AppServer(home,30) as api:
                    listing = api.call("thread/list",{"limit":20,"sourceKinds":["vscode"]})["result"]["data"]
                    self.assertIn(child,[item["id"] for item in listing])
                    persisted = api.call("thread/read",{"threadId":child,"includeTurns":False})["result"]["thread"]
                    self.assertEqual(persisted["forkedFromId"],source)
                    self.assertEqual(persisted["projectId"],project)
                    self.assertEqual(persisted["cwd"],str(cwd))
                    self.assertEqual(persisted["name"],expected)
                source=child
