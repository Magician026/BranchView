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
    def test_new_and_legacy_configuration_are_opt_in(self):
        with TemporaryDirectory() as folder:
            home = Path(folder)
            app = server.BranchService(home, home / 'store')
            self.assertFalse(app.state['enabled'])
            self.assertEqual(app.snapshot()['naming']['model'], '')
            (home / 'store').mkdir()
            (home / 'store' / 'titles.json').write_text(json.dumps({'enabled': True, 'records': {}}))
            migrated = server.BranchService(home, home / 'store')
            self.assertFalse(migrated.state['enabled'])
            self.assertTrue(migrated.state['legacyEnabled'])

    def test_enable_requires_model_and_keeps_loopback_configuration(self):
        with TemporaryDirectory() as folder:
            app = server.BranchService(Path(folder), Path(folder) / 'store')
            with self.assertRaisesRegex(ValueError, '选择一个本地模型'):
                app.handle('automatic', {'enabled': True})
            snap = app.handle('automatic', {'enabled': True, 'model': 'qwen2.5:7b',
                                           'language': 'auto', 'endpoint': 'http://localhost:11434'})
            self.assertTrue(snap['enabled'])
            self.assertEqual(snap['naming']['model'], 'qwen2.5:7b')
            with self.assertRaises(ValueError):
                app.handle('automatic', {'enabled': True, 'endpoint': 'https://example.com'})

    def test_model_listing_and_openai_payload_are_local_only(self):
        with patch.object(naming, '_request_json', side_effect=[{'models': [{'name': 'qwen'}]},
                                                                 {'data': [{'id': 'mlx-model'}]}]) as request:
            self.assertEqual(naming.list_models({'provider': 'ollama'}), ['qwen'])
            self.assertEqual(naming.list_models({'provider': 'openai', 'endpoint': 'http://127.0.0.1:1234/v1'}), ['mlx-model'])
            self.assertEqual(request.call_args_list[0].args[0], 'http://127.0.0.1:11434/api/tags')
            self.assertEqual(request.call_args_list[1].args[0], 'http://127.0.0.1:1234/v1/models')
        for endpoint in ('https://127.0.0.1:11434', 'http://example.com', 'http://127.0.0.1:11434/x'):
            with self.assertRaises(naming.NamingError):
                naming.validate_endpoint(endpoint)

    def test_openai_compatible_chat_payload(self):
        with patch.object(naming, '_request_json', return_value={
                'choices': [{'message': {'content': '{"title":"Ablation · Verify metrics","summary":"Compare runs."}'}}]}) as request:
            result = naming._post({'messages': [{'role': 'user', 'content': 'x'}]},
                                  {'provider': 'openai', 'model': 'mlx-8b', 'endpoint': 'http://127.0.0.1:1234/v1'})
        self.assertEqual(result['title'], 'Ablation · Verify metrics')
        url, payload = request.call_args.args[:2]
        self.assertEqual(url, 'http://127.0.0.1:1234/v1/chat/completions')
        self.assertEqual(payload['model'], 'mlx-8b')
        self.assertEqual(payload['response_format'], {'type': 'json_object'})

    def test_snapshot_exposes_bilingual_error_messages_and_model_config(self):
        with TemporaryDirectory() as folder:
            app = server.BranchService(Path(folder), Path(folder) / 'store')
            snapshot = app.snapshot()
            self.assertEqual(snapshot['naming']['language'], 'auto')
            self.assertIn('model_required', snapshot['errorMessages'])
            self.assertIn('en', snapshot['errorMessages']['model_required'])
            self.assertIn('zh', snapshot['errorMessages']['model_required'])

    def test_model_discovery_does_not_hold_service_lock(self):
        with TemporaryDirectory() as folder:
            app = server.BranchService(Path(folder), Path(folder) / 'store')
            entered = __import__('threading').Event()
            release = __import__('threading').Event()
            def slow_models(config):
                entered.set()
                release.wait(2)
                return ['test-model']
            with patch.object(naming, 'list_models', side_effect=slow_models):
                result = {}
                thread = __import__('threading').Thread(target=lambda: result.setdefault(
                    'value', app.handle('models', {'provider': 'ollama'})))
                thread.start()
                self.assertTrue(entered.wait(1))
                # A refresh must acquire the same service lock while discovery
                # is in flight. It should not wait for the model endpoint.
                with patch.object(app.reader, 'scan', return_value=[]):
                    app.refresh()
                release.set()
                thread.join(2)
            self.assertEqual(result['value'], ['test-model'])

    def test_config_change_during_generation_cannot_write_old_title(self):
        with TemporaryDirectory() as folder:
            home = Path(folder)
            app = server.BranchService(home, home / 'store')
            app.state.update(enabled=True, enabledByUser=True,
                             naming={**naming.DEFAULT_CONFIG, 'model': 'old-model'})
            app.rows = {'c': child()}
            app.history = events()
            entered = __import__('threading').Event()
            release = __import__('threading').Event()
            def slow_generate(*args, **kwargs):
                entered.set()
                release.wait(2)
                return '实验 · 旧模型结果', '不应写入'
            with patch.object(naming, 'generate', side_effect=slow_generate), \
                 patch.object(server.codex_api, 'rename') as rename:
                thread = __import__('threading').Thread(target=app.work_one)
                thread.start()
                self.assertTrue(entered.wait(1))
                app.handle('automatic', {'enabled': True, 'model': 'new-model'})
                release.set()
                thread.join(2)
                rename.assert_not_called()
                self.assertNotIn('c', app.state['records'])

    def test_english_titles_follow_language_without_chinese_regex(self):
        row = {**child(), 'turns': ['Compare recall and latency'], 'first': 'Compare recall and latency',
               'last': 'Compare recall and latency', 'fork': 'Please compare both runs', 'answer': 'Use the same benchmark.'}
        seen = {}
        def output(payload):
            seen['system'] = payload['messages'][0]['content']
            return {'title': 'Ablation study · Verify metrics', 'summary': 'Compare two benchmark runs.'}
        title, summary = naming.generate(row, 'Research', [], output,
                                         {'model': 'test', 'language': 'en'})
        self.assertEqual(title, 'Ablation study · Verify metrics')
        self.assertIn('offline conversation title', seen['system'].lower())
        self.assertEqual(summary, 'Compare two benchmark runs.')

    def test_auto_language_uses_new_requests_only(self):
        def answer(payload):
            self.assertIn('offline conversation title', payload['messages'][0]['content'])
            self.assertIn('First new request', payload['messages'][1]['content'])
            return {'title': 'Caching · Compare hit rates', 'summary': 'Compare two runs.'}
        row = {**child(), 'turns': ['Please compare the cache hit rates.']}
        title, _ = naming.generate(row, '中文主线', ['相邻分支'], answer)
        self.assertEqual(title, 'Caching · Compare hit rates')
        self.assertEqual(naming._language(['比较 cache 命中率'], 'auto'), 'zh')

    def test_local_endpoint_validation_and_normalization(self):
        self.assertEqual(naming.validate_endpoint('http://localhost:11434/api/'), 'http://localhost:11434')
        for endpoint in ['http://[::1', 'http://127.0.0.1:99999', 'http://localhost:abc',
                         'http://localhost?token=abc', 'http://localhost@remote.test']:
            with self.assertRaises(naming.NamingError):
                naming.validate_endpoint(endpoint)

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
            app.state['enabled'] = True
            app.state['enabledByUser'] = True
            app.state['naming']['model'] = 'test-model'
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
