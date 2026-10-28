# -*- coding: utf-8 -*-
"""closure 30 键逐键源码抽审记录：正控制 + 篡改必须拒收。"""
import copy
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS))

import build_closure_source_review as builder  # noqa: E402
import verify_closure_source_review as review  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / '_out/closure_tests/p1'


class SourceReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from .test_closure_records import build_artifacts
        cls.out = build_artifacts()
        cls.payload = review._load(None)

    def test_positive_control(self):
        self.assertEqual(review.validate(self.payload, self.out), [])
        self.assertEqual(len(self.payload['entries']), review.TOTAL)

    def test_notes_are_human_and_unique(self):
        notes = [e['note'] for e in self.payload['entries']]
        self.assertTrue(all(len(note) >= 20 for note in notes))
        self.assertEqual(len(set(notes)), len(notes))

    def test_obligation_labels_come_from_records(self):
        from script_model.wire.closure_inputs import load_roster
        omega = load_roster()[0]
        records = {r['id']: r for r in (
            __import__('json').loads(line) for line in (
                OUT / 'closure_records.jsonl').read_text(
                    encoding='utf-8').splitlines() if line)}
        del omega
        for entry in self.payload['entries']:
            rec = records[entry['id']]
            with self.subTest(key=entry['id']):
                self.assertEqual(entry['obligation'], rec['obligation'])
                self.assertEqual(entry['obligation'],
                                 entry['id'].split('#')[2])
                self.assertEqual(entry['representation'],
                                 rec['representations'][0]['kind'])

    def test_selection_covers_all_obligations_cards_and_domains(self):
        entries = self.payload['entries']
        self.assertEqual({e['obligation'] for e in entries},
                         {'O-ACTION', 'O-REPR-STRUCT', 'O-DECL-ATTR',
                          'O-TRIGGER', 'O-CONDITION', 'O-COST', 'O-TARGET',
                          'O-OPERATION', 'O-LIMIT', 'O-DURATION', 'O-REG',
                          'O-DEP', 'O-IDENT', 'O-FIDELITY'})
        paths = {e['path'] for e in entries}
        self.assertEqual(len([p for p in paths if p.startswith('script/c')]),
                         8)
        self.assertIn('script/utility.lua', paths)

    def test_mutations_rejected(self):
        base = self.payload
        cases = []

        rec = copy.deepcopy(base)
        rec['entries'][0]['lua_excerpt'] = 'Duel.PayLPCost(tp,300)'
        cases.append(('excerpt', rec))

        rec = copy.deepcopy(base)
        rec['entries'][1]['statement_line'] += 3
        cases.append(('line', rec))

        rec = copy.deepcopy(base)
        rec['entries'][2]['source_sha256'] = '0' * 64
        cases.append(('sha', rec))

        rec = copy.deepcopy(base)
        rec['entries'][3]['note'] = ''
        cases.append(('note', rec))

        rec = copy.deepcopy(base)
        rec['entries'][4]['ptr'] = '/functions/forged/body/body/0'
        cases.append(('ptr', rec))

        rec = copy.deepcopy(base)
        rec['entries'].append(copy.deepcopy(rec['entries'][0]))
        cases.append(('duplicate', rec))

        rec = copy.deepcopy(base)
        rec['entries'][0]['v2_node'] = {'node': 'FORGED'}
        cases.append(('v2_node', rec))

        rec = copy.deepcopy(base)
        rec['entries'][0]['obligation'] = 'O-FORGED'
        cases.append(('obligation', rec))

        rec = copy.deepcopy(base)
        rec['entries'][0]['zip_sha256'] = '0' * 64
        cases.append(('zip_sha', rec))

        rec = copy.deepcopy(base)
        p1 = next(x for x in rec['entries']
                  if x['id'] == 'script/c11125718.lua#/effects/0#O-REG')
        p2 = next(x for x in rec['entries']
                  if x['id'] == 'script/c18724123.lua#/effects/0#O-REG')
        p1['path'] = p2['path']
        p1['source_sha256'] = p2['source_sha256']
        cases.append(('cross_card_splice', rec))

        rec = copy.deepcopy(base)
        rec['entries'][3]['lua_excerpt'] = 'c:RegisterEffect(e1)'
        cases.append(('excerpt_splice', rec))

        rec = copy.deepcopy(base)
        rec['entries'][3]['representation'] = 'struct_slot'
        cases.append(('representation', rec))

        rec = copy.deepcopy(base)
        rec['entries'][10]['lua_excerpt'] = None
        cases.append(('excerpt_missing', rec))

        rec = copy.deepcopy(base)
        rec['entries'][5]['checks'] = rec['entries'][5]['checks'][:2]
        cases.append(('checks', rec))

        for name, payload in cases:
            with self.subTest(case=name):
                self.assertNotEqual(review.validate(payload, self.out), [])

    def test_generator_selection_is_deterministic(self):
        from script_model.wire.closure_inputs import load_roster
        records = {r['id']: r for r in (
            __import__('json').loads(line) for line in (
                OUT / 'closure_records.jsonl').read_text(
                    encoding='utf-8').splitlines() if line)}
        obligations = {k: records[k]['obligation'] for k in records}
        keys = sorted(load_roster()[0])
        first = builder._select(keys, obligations)
        self.assertEqual(first, builder._select(keys, obligations))
        self.assertEqual(len(first), builder.TOTAL)
        self.assertEqual(first, [e['id'] for e in self.payload['entries']])


if __name__ == '__main__':
    unittest.main()
