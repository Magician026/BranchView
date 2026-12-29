from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sqlite3
import unittest
from unittest.mock import patch

import naming
import server


def events():
    return {'p': [(10, '题目')], 'c': [(20.2, '题目'), (20.6, '题目 (2)')]}


def child():
    return dict(id='c', parent='p', title='问题', name='题目 (2)', updated=30, created=20,
                turns=['如何验证？'], first='如何验证？', last='如何验证？', fork='试试两个批次。',
                forkConfidence='exact', forkTurn=1, forkRole='assistant', answer='比较成功率。',
                count=1, active=False, archived=False, project='示例')


class NamingTests(unittest.TestCase):
    def test_default_requires_quick_inheritance_and_no_later_changes(self):
        row = child()
        self.assertTrue(naming.is_default(row, events()))
        for history in [
            {'p': [], 'c': events()['c']},
            {'p': [(10, '另一题')], 'c': events()['c']},
            {'p': events()['p'], 'c': [(20, '题目'), (100, '题目 (2)')]},
            {'p': events()['p'], 'c': events()['c'] + [(25, '手动标题'), (30, '题目 (2)')]},
            {'p': events()['p'], 'c': [(20, '题目 (2)')]},
        ]:
            self.assertFalse(naming.is_default(row, history))
        self.assertFalse(naming.is_default({**row,'name': '自己设定'}, events()))

    def test_inherited_content_and_unfinished_turns_are_skipped(self):
        for flags in ({'count': 0}, {'active': True}, {'forkConfidence': 'unknown'}, {'updated': 94}):
            self.assertEqual(server.status({**child(), **flags}, events(), None, 100), 'waiting')
        self.assertEqual(server.status({**child(), 'parent': None}, events(), None, 100), 'root')
        self.assertEqual(server.status({**child(), 'archived': True}, events(), None, 100), 'keep')

    def test_local_format_and_duplicate_validation(self):
        def output(data):
            return {'title': '消融实验 · 核对指标', 'summary': '对比三组实验。'}
        self.assertEqual(naming.generate(child(),'原任务',[],output)[0], '消融实验 · 核对指标')
        with self.assertRaises(naming.NamingError):
            naming.generate(child(),'原任务',['消融实验 · 核对指标'],output)
        with self.assertRaises(naming.NamingError):
            naming.generate(child(),'原任务',[],lambda data: {'title':'无动作','summary':'测试'})

    def test_real_queue_with_fake_model_and_codex_and_undo(self):
        with TemporaryDirectory() as folder:
            home = Path(folder)
            with closing(sqlite3.connect(home / 'state_5.sqlite')) as db, db:
                db.execute('CREATE TABLE threads(id TEXT, name TEXT, updated_at INTEGER, archived INTEGER)')
                db.execute("INSERT INTO threads VALUES ('c', '题目 (2)', 30, 0)")
            app=server.BranchService(home,home/'store')
            app.rows={'c':child()}
            app.history=events()
            new='实验 · 验证结果'
            with patch.object(naming, 'title_history', return_value=events()), \
                 patch.object(naming, 'generate', return_value=(new,'试验摘要')), \
                 patch.object(server.codex_api, 'rename', return_value=new) as rename:
                self.assertTrue(app.work_one())
                rename.assert_called_once_with('c','题目 (2)',new,home=home)
                self.assertFalse(app.work_one())
                self.assertEqual(app.current(app.rows['c']), 'auto')
                self.assertNotIn('如何验证',app.path.read_text())
                app.handle('restore',{'id':'c'})
                self.assertEqual(app.current(app.rows['c']), 'restored')
                self.assertFalse(app.work_one())
                self.assertEqual(rename.call_count, 2)
                self.assertEqual(json.loads(app.path.read_text())['records']['c']['stage'],'restored')
                app.rows['c']['name']='手改标题'
                self.assertEqual(app.current(app.rows['c']), 'keep')

    def test_edit_during_inference_aborts_before_write(self):
        with TemporaryDirectory() as folder:
            home = Path(folder)
            app=server.BranchService(home,home/'store')
            app.rows={'c':child()}
            app.history=events()
            changed=events()
            changed['c'].append((40, '保留这个名字'))
            with patch.object(naming, 'title_history', return_value=changed), \
                 patch.object(naming, 'generate', return_value=('测试 · 重跑','摘要')), \
                 patch.object(server.codex_api, 'rename') as rename:
                self.assertFalse(app.work_one())
                rename.assert_not_called()
                self.assertFalse(app.path.exists())
