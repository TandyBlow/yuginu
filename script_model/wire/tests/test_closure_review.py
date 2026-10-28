# -*- coding: utf-8 -*-
"""closure 独立复核整改回归：21 项产物错件 + 四个入口接线 + 隔离边界。"""
import contextlib
import copy
import io
import json
import pathlib
import shutil
import sys
import unittest

from .test_closure_records import build_artifacts

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS))

import verify_closure_contract as contract  # noqa: E402
import verify_closure_fidelity as fidelity  # noqa: E402
import verify_closure_independent as independent  # noqa: E402
import verify_closure_payloads as payloads  # noqa: E402
import verify_closure_replay as replay  # noqa: E402
import verify_closure_rows as rows  # noqa: E402


def _jsonl(path):
    return [json.loads(line) for line in path.read_text(
        encoding='utf-8').splitlines() if line]


def _first(records, kind):
    rec = next(r for r in records
               if r['representations'][0]['kind'] == kind)
    return rec


def mutations(records, cards, run):
    """复核报告的 21 项产物错件（键名与复核目录一致）。"""
    out = []
    rec = copy.deepcopy(records)
    rec[0]['representations'] = []
    out.append(('empty_representations', rec, cards, run))
    rec = copy.deepcopy(records)
    rec[0]['obligation'] = True
    out.append(('wrong_obligation', rec, cards, run))
    rec = copy.deepcopy(records)
    rec[0].update(claim='not_applicable', basis_id='EX-TEXT-ONLY')
    out.append(('misapplied_exemption', rec, cards, run))
    rec = copy.deepcopy(records)
    cost = next(r for r in rec if r['obligation'] == 'O-COST')
    target = next(r for r in rec if r['obligation'] == 'O-TARGET')
    cost['representations'] = copy.deepcopy(target['representations'])
    cost['deps'] = copy.deepcopy(target['deps'])
    cost['evidence']['target_refs'] = copy.deepcopy(
        target['evidence']['target_refs'])
    out.append(('wrong_handler_known_definition', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'identity_proof')['representations'][0]['payload'][
        'recv_kind'] = 'Group'
    out.append(('wrong_identity_known_kind', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'action_ref')['representations'][0]['payload'][
        'primitive_id'] = 'PC-SET-TYPE'
    out.append(('wrong_action_known_primitive', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'dep_record')['representations'][0]['payload']['target'][
        'primitive_id'] = 'PC-DUEL-PAYLPCOST'
    out.append(('wrong_dep_known_primitive', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'decl_slot')['representations'][0]['payload']['arg'][
        'const_ref'] = 'EFFECT_DIRECT_ATTACK'
    out.append(('wrong_decl_const', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'decl_slot')['representations'][0]['payload'][
        'effect_binding'] = ('/functions/c11125718.initial_effect/body/'
                             'body/3/expr')
    out.append(('wrong_effect_binding', rec, cards, run))
    rec = copy.deepcopy(records)
    for r in rec:
        r['deps'] = []
    out.append(('drop_all_dependencies', rec, cards, run))
    rec = copy.deepcopy(records)
    rec[0]['deps'] = [{'kind': 'instance', 'key': rec[0]['id'],
                       'domain_ref': None, 'primitive_id': None}]
    out.append(('unproved_self_cycle', rec, cards, run))
    rec = copy.deepcopy(records)
    choices = [r for r in rec
               if r['id'].startswith('script/c64892035.lua#/effects/')]
    choices[0]['representations'][0]['payload'] = copy.deepcopy(
        choices[1]['representations'][0]['payload'])
    choices[0]['deps'] = copy.deepcopy(choices[1]['deps'])
    out.append(('wrong_lifecycle_existing_object', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'value_expression')['representations'][0]['payload'][
        'parent_struct']['slot_ptr'] += '/999'
    out.append(('wrong_value_parent_subslot', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'struct_slot')['representations'][0]['payload'][
        'child_keys'] = []
    out.append(('empty_structure_children', rec, cards, run))
    rec = copy.deepcopy(records)
    rec[0]['representations'][0]['identity']['function'] = 'FORGED_FUNCTION'
    out.append(('wrong_function_identity', rec, cards, run))
    rec = copy.deepcopy(records)
    for r in rec:
        r['evidence']['target_refs'] = []
    out.append(('drop_target_refs', rec, cards, run))
    ru = copy.deepcopy(run)
    ru['schema'] = 'FORGED'
    ru['exit_code'] = 2
    ru['inputs']['node_ledger_sha256'] = '0' * 64
    ru['contract_versions']['criteria'] = 'FORGED'
    out.append(('run_schema_exit_inputs', records, cards, ru))
    ru = copy.deepcopy(run)
    ru['counts'].update(base_pass=999, base_fail=999, domains_closed=0,
                        root_total=0, cards_closed=8.0)
    out.append(('run_unchecked_counts', records, cards, ru))
    cs = copy.deepcopy(cards)
    dom = next(c for c in cs if c['scope'] == 'domain')
    dom['identity']['script_sha256'] = '0' * 64
    dom['supports_roots'] = []
    out.append(('domain_identity_supports', records, cs, run))
    cs = copy.deepcopy(cards)
    cs[0] = copy.deepcopy(cs[1])
    out.append(('duplicate_root_missing_other', records, cs, run))
    rec = copy.deepcopy(records)
    for i, r in enumerate(rec):
        rec[i] = dict(reversed(list(r.items())))
    out.append(('key_order', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'limit_slot')['representations'][0]['payload']['count'] = True
    out.append(('limit_count_bool', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'limit_slot')['representations'][0]['payload']['count'] = 1.0
    out.append(('limit_count_float', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'fidelity_report')['representations'][0]['payload'][
        'mismatches'] = False
    out.append(('fidelity_mismatches_bool', rec, cards, run))
    rec = copy.deepcopy(records)
    dep = next(r for r in rec if r['representations'][0]['kind'] ==
               'dep_record' and r['representations'][0]['payload']['args'])
    dep['representations'][0]['payload']['args'][0]['FORGED'] = 'extra'
    out.append(('dep_arg_extra_key', rec, cards, run))
    rec = copy.deepcopy(records)
    _first(rec, 'action_ref')['representations'][0]['payload']['args'][
        0].update(slot=99, ptr='/FORGED')
    out.append(('action_arg_slot_ptr', rec, cards, run))
    rec = copy.deepcopy(records)
    drop = {r['id'] for r in rec
            if r['id'].startswith('script/utility.lua#/functions/'
                                  'Auxiliary.AddCodeList/')}
    rec = [r for r in rec if r['id'] not in drop]
    out.append(('domain_open_dependency_hidden', rec, cards, run))
    return out


class ReviewRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = build_artifacts()
        cls.records = _jsonl(cls.out / 'closure_records.jsonl')
        cls.cards = _jsonl(cls.out / 'closure_cards.jsonl')
        cls.run_json = json.loads((cls.out / 'closure_run.json').read_text(
            encoding='utf-8'))
        cls.work = pathlib.Path(__file__).resolve().parents[2] / \
            '_out/closure_tests/review'

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def _write(self, records, cards, run, sort_keys=True):
        shutil.rmtree(self.work, ignore_errors=True)
        self.work.mkdir(parents=True)
        (self.work / 'closure_records.jsonl').write_text(
            '\n'.join(json.dumps(r, ensure_ascii=False, sort_keys=sort_keys)
                      for r in records) + '\n', encoding='utf-8',
            newline='\n')
        (self.work / 'closure_cards.jsonl').write_text(
            '\n'.join(json.dumps(c, ensure_ascii=False, sort_keys=sort_keys)
                      for c in cards) + '\n', encoding='utf-8',
            newline='\n')
        (self.work / 'closure_run.json').write_text(
            json.dumps(run, ensure_ascii=False, sort_keys=True) + '\n',
            encoding='utf-8', newline='\n')

    def test_positive_control(self):
        self._write(self.records, self.cards, self.run_json)
        self.assertEqual(contract.validate(self.work), [])

    def test_all_review_mutations_rejected(self):
        for name, rs, cs, ru in mutations(self.records, self.cards,
                                          self.run_json):
            with self.subTest(case=name):
                self._write(rs, cs, ru, sort_keys=name != 'key_order')
                self.assertNotEqual(contract.validate(self.work), [])

    def test_each_entry_rejects_shared_defect(self):
        rs, cs, ru = None, None, None
        for name, a, b, c in mutations(self.records, self.cards,
                                       self.run_json):
            if name == 'wrong_handler_known_definition':
                rs, cs, ru = a, b, c
                break
        self._write(rs, cs, ru)
        base = replay.context(payloads)
        old_argv = sys.argv
        try:
            sys.argv = ['verify_closure_fidelity.py', str(self.work)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rows.main(self.work), 1)
                self.assertEqual(replay.main(self.work, base), 1)
                self.assertEqual(independent.main(self.work), 1)
                self.assertEqual(fidelity.main(), 1)
        finally:
            sys.argv = old_argv
