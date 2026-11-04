"""Targeted negative cases for evidence and counting boundaries."""
import ast
import csv
import json
import pathlib
import sqlite3
import tempfile
import unittest
from .common import dumps, read_lines, ro
from .history import effect_types
from .lua_evidence import inventory
from .static_values import local_bindings, values


class AuditTests(unittest.TestCase):
    def test_finite_tuple_loop_and_unknown(self):
        node = ast.parse("pairs=[('a','DESTROY'),('b','BANISH')]\nfor p,t in pairs:\n pass")
        bindings = local_bindings(node)
        self.assertEqual(values(ast.Name(id='t'), bindings), {'DESTROY', 'BANISH'})
        self.assertEqual(values(ast.parse('runtime.name', mode='eval').body, bindings), set())
        self.assertEqual(values(ast.parse("'TRIGGER_' + eff._trigger_condition.name", mode='eval').body,
                                {}, ['IGNITION', 'PASSIVE']), {'TRIGGER_IGNITION', 'TRIGGER_PASSIVE'})

    def test_meta_only_historical_group_is_retained(self):
        self.assertEqual(effect_types('  E1 触发=PASSIVE |  | M: (MANDATORY =True) (CHAIN =False)'),
                         ([], ['MANDATORY', 'CHAIN']))
        self.assertEqual(effect_types('效果: 「(DESTROY)」'), ([], []))

    def test_readonly_missing_database_never_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'missing.sqlite3'
            with self.assertRaises(sqlite3.OperationalError):
                ro(path)
            self.assertFalse(path.exists())

    def test_empty_pool_is_rejected(self):
        from .text import scan
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp)
            (out / 'inputs').mkdir()
            (out / 'manifest.json').write_text('{"environment":{}}', encoding='utf-8')
            c = sqlite3.connect(out / 'inputs/cards.cdb')
            c.execute('CREATE TABLE datas(id INTEGER)')
            c.close()
            with self.assertRaisesRegex(ValueError, 'Empty card pool'):
                scan(out, 1)

    def test_source_call_dedup_and_cost_operation_separation(self):
        call = {'node': 'Call', 'callee': {'node': 'Field',
                'obj': {'node': 'Name', 'id': 'Duel'}, 'name': 'Destroy'},
                'args': [{'node': 'Name', 'id': 'g'}, {'node': 'ConstRef', 'name': 'REASON_COST'}]}
        script = {'card_id': 1, 'functions': {
            's.cost': {'body': {'node': 'Block', 'body': [{'node': 'CallStep', 'span': 3, 'expr': call}]}},
            's.op': {'body': {'node': 'Block', 'body': [{'node': 'CallStep', 'span': 8, 'expr': call}]}}},
            'effects': [{'node_id': 'e1', 'origin': 'clone', 'register': ['registered'],
                         'handlers': {'cost': 'fn/s.cost', 'operation': 'fn/s.op'},
                         'op_info': [{'duplicate_index': call}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp)
            p = out / 'inputs/script_model/_out'
            p.mkdir(parents=True)
            c = sqlite3.connect(p / 'v2.sqlite3')
            c.execute('CREATE TABLE v2_script(path,kind,sha256,json,error)')
            c.execute('INSERT INTO v2_script VALUES(?,?,?,?,?)', ('script/c1.lua', 'card', 'h', dumps(script), None))
            c.commit()
            c.close()
            result = inventory(out)
            self.assertEqual(result['destroy_source_calls'], 2)
            records = list(read_lines(out / 'lua-calls.jsonl.gz'))
            self.assertEqual({r['effect_routes'][0]['slot'] for r in records}, {'cost', 'operation'})
            with (out / 'destroy-evidence.csv').open(encoding='utf-8', newline='') as f:
                ev = list(csv.DictReader(f))
            self.assertTrue(all(r['grade'] == '' and r['status'].startswith('unresolved') for r in ev))


if __name__ == '__main__':
    unittest.main()
