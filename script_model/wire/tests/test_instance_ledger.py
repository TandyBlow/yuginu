# -*- coding: utf-8 -*-
"""逐实例账本：分母照抄冻结账本，四类判定互斥穷举，`no_record` 归因现场取证。"""
import json
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import instance_ledger as il  # noqa: E402


def instance(ptr, obligation='O-DEP', status='gap', path='script/x.lua'):
    return {'id': f'{path}#{ptr}#{obligation}', 'obligation': obligation,
            'status': status}


class ClassifyTests(unittest.TestCase):

    def setUp(self):
        self.kinds = {'Duel.SendtoGrave': 'engine_action'}

    def _run(self, inst, records=(), effects=()):
        by_id = {record['id']: record for record in records}
        by_ptr = {}
        for record in records:
            ptr = (record.get('evidence') or {}).get('source_ptr')
            if ptr:
                by_ptr.setdefault(ptr, set()).add(record['obligation'])
        return il.classify(inst, inst['id'].split('#')[0], by_id, by_ptr,
                           set(effects), self.kinds)

    def test_exact_record_wins(self):
        record = {'id': 'script/x.lua#/functions/x.f/body/body/0/expr#O-DEP',
                  'obligation': 'O-DEP',
                  'evidence': {'source_ptr': '/functions/x.f/body/body/0/expr'}}
        verdict = self._run(instance('/functions/x.f/body/body/0/expr'), [record])
        self.assertEqual(verdict['class'], 'record_exact')

    def test_sibling_obligation_is_not_exact(self):
        record = {'id': 'script/x.lua#/functions/x.f/body/body/0/expr#O-REPR-STRUCT',
                  'obligation': 'O-REPR-STRUCT',
                  'evidence': {'source_ptr': '/functions/x.f/body/body/0/expr'}}
        verdict = self._run(instance('/functions/x.f/body/body/0/expr'), [record])
        self.assertEqual(verdict['class'], 'record_same_ptr')
        self.assertEqual(verdict['reason'], 'other_obligation_same_ptr')

    def test_effect_key_without_records(self):
        verdict = self._run(instance('/effects/2', obligation='O-REG'))
        self.assertEqual(verdict['reason'], 'effect_key_without_records')

    def test_effect_attr_without_records(self):
        verdict = self._run(instance('/effects/2/attrs/1', obligation='O-DECL-ATTR'))
        self.assertEqual(verdict['reason'], 'effect_attr_without_records')

    def test_effect_prefix_with_records(self):
        verdict = self._run(instance('/effects/2/attrs/1', obligation='O-DECL-ATTR'),
                            effects={'/effects/2'})
        self.assertEqual(verdict['class'], 'record_effect_prefix')
        self.assertIsNone(verdict['reason'])

    def test_script_level_pointer(self):
        verdict = self._run(instance('/source', obligation='O-FIDELITY'))
        self.assertEqual(verdict['reason'], 'script_level_no_instance_record')

    def test_statement_pointer_unresolved(self):
        verdict = self._run(instance('/functions/x.f/body/body/9/expr'))
        self.assertEqual(verdict['reason'], 'statement_pointer_unresolved')

    def test_unknown_pointer_shape_is_not_hidden(self):
        verdict = self._run(instance('/wat/1'))
        self.assertEqual(verdict['reason'], 'pointer_shape_unknown')


class RunTests(unittest.TestCase):
    """小样本端到端：分母等于账本里的开放实例条数，已翻译/不适用不计入。"""

    def test_counts_follow_the_ledger(self):
        import tempfile

        rows = [
            {'path': 'script/x.lua', 'primary_class': 'dependency_site',
             'translation': [
                 {'id': 'script/x.lua#/functions/x.f/body/body/0/expr#O-DEP',
                  'obligation': 'O-DEP', 'status': 'gap'},
                 {'id': 'script/x.lua#/functions/x.f/body/body/1/expr#O-DEP',
                  'obligation': 'O-DEP', 'status': 'translated'},
                 {'id': 'script/x.lua#/effects/0#O-REG', 'obligation': 'O-REG',
                  'status': 'unproven'}]},
            {'path': 'script/x.lua', 'primary_class': 'effect_record',
             'translation': [
                 {'id': 'script/x.lua#/effects/0#O-DECL-ATTR',
                  'obligation': 'O-DECL-ATTR', 'status': 'not_applicable'}]},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            ledger = tmp / 'ledger.jsonl'
            ledger.write_text('\n'.join(json.dumps(row) for row in rows) + '\n',
                              encoding='utf-8')
            (tmp / 'delivery' / 'records').mkdir(parents=True)
            (tmp / 'delivery' / 'records' / 'x.lua.jsonl').write_text(
                json.dumps({'id': 'script/x.lua#/functions/x.f/body/body/0/expr#O-DEP',
                            'obligation': 'O-DEP',
                            'evidence': {'source_ptr':
                                         '/functions/x.f/body/body/0/expr'}}) + '\n',
                encoding='utf-8')
            result = il.run(ledger, tmp / 'delivery', tmp / 'out', heartbeat=0)
        self.assertEqual(result['instances'], 2)
        self.assertEqual(result['classes'],
                         {'no_record': 1, 'record_exact': 1})
        self.assertEqual(result['reasons'], {'effect_key_without_records': 1})


if __name__ == '__main__':
    unittest.main()
