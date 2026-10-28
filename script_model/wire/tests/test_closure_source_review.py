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

    def test_selection_covers_obligations_cards_and_domains(self):
        entries = self.payload['entries']
        obligations = {e['obligation'] for e in entries}
        self.assertGreaterEqual(len(obligations), 14)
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
        rec['entries'][5]['checks'] = rec['entries'][5]['checks'][:2]
        cases.append(('checks', rec))

        for name, payload in cases:
            with self.subTest(case=name):
                self.assertNotEqual(review.validate(payload, self.out), [])

    def test_generator_selection_is_deterministic(self):
        from script_model.wire.closure_inputs import load_roster
        keys = sorted(load_roster()[0])
        self.assertEqual(builder._select(keys, {}),
                         builder._select(keys, {}))
        self.assertEqual(len(builder._select(keys, {})), builder.TOTAL)


if __name__ == '__main__':
    unittest.main()
