# -*- coding: utf-8 -*-
"""closure 保真结构回归：正控制、D 域承重、复核四探针、记录载荷对账。"""
import hashlib
import json
import pathlib
import sys
import unittest

from script_model.wire.closure_fidelity import read_zip_lua
from script_model.wire.closure_fidelity_v2 import report
from script_model.wire.closure_v2 import doc

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS))

import verify_closure_fidelity as fidelity  # noqa: E402
from verify_closure_context import DOMAIN_PATH, REQUEST, doc_at, jsonl  # noqa: E402
from verify_closure_scan import lua_inventory as verify_lua  # noqa: E402
from verify_closure_scan_v2 import inventory as verify_v2  # noqa: E402

DOMAIN_FNS = ['Auxiliary.AddCodeList', 'Auxiliary.EnableChangeCode',
              'Auxiliary.TRUE', 'bit.band']
PROBES = [
    ('branch_scope', 'script/c16229315.lua',
     '\tif g:GetCount()>0 then\r\n\t\tDuel.SendtoGrave(g,REASON_EFFECT)'
     '\r\n\tend',
     '\tif g:GetCount()>0 then\r\n\tend\r\n\tDuel.SendtoGrave(g,REASON_EFFECT)'),
    ('argument_grouping', 'script/c18325492.lua',
     'return bit.band(r,REASON_BATTLE)~=0',
     'return bit.band(r,REASON_BATTLE~=0)'),
    ('logical_operator', 'script/utility.lua', 'loc=location or loc',
     'loc=location and loc'),
    ('call_field_syntax', 'script/c11125718.lua',
     'e1:SetCode(EFFECT_PIERCE)', 'e1.SetCode(EFFECT_PIERCE)'),
]


class FidelityStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = pathlib.Path(__file__).resolve().parents[2] / \
            '_out/closure_tests/p1'
        from .test_closure_records import build_artifacts
        cls.out = build_artifacts()

    def test_card_positive_controls(self):
        for path in REQUEST:
            names = sorted(doc(path)['functions'])
            with self.subTest(path=path):
                self.assertIsNotNone(report(read_zip_lua(path), doc(path),
                                            names))

    def test_empty_statement_is_not_a_statement(self):
        """`;` 是空语句：不产出 noop 伪语句，含 `;` 的真实卡保真通过。"""
        from script_model.wire.closure_fidelity import (parse_definition,
                                                       script_layout)
        from script_model.wire.closure_fidelity_statements import Parser
        from script_model.wire.closure_fidelity_tokens import tokenize
        body = Parser(list(tokenize('function f()\r\n\tg()\r\n\t;\r\nend'))) \
            .chunk()
        self.assertEqual(body[0][4],
                         [['callstmt', ['call', ['name', 'g'], []]]])
        path = 'script/c21070956.lua'
        names = sorted(doc(path)['functions'])
        self.assertIsNotNone(report(read_zip_lua(path), doc(path), names))
        self.assertIsNotNone(parse_definition(
            script_layout(read_zip_lua(path), True)[1]['c21070956.cost'],
            'c21070956.cost'))

    def test_domain_positive_controls(self):
        src = read_zip_lua(DOMAIN_PATH)
        for fn in DOMAIN_FNS:
            with self.subTest(fn=fn):
                self.assertIsNotNone(report(src, doc(DOMAIN_PATH), [fn]))

    def test_all_domain_together(self):
        src = read_zip_lua(DOMAIN_PATH)
        self.assertIsNotNone(report(src, doc(DOMAIN_PATH), DOMAIN_FNS))

    def test_verifier_scanner_matches_v2(self):
        for path in REQUEST + [DOMAIN_PATH]:
            names = (sorted(doc(path)['functions']) if path != DOMAIN_PATH
                     else DOMAIN_FNS)
            src = read_zip_lua(path)
            with self.subTest(path=path):
                self.assertEqual(
                    verify_lua(src, names, path != DOMAIN_PATH),
                    verify_v2(doc(path), names))

    def test_recorded_payloads_match_rescan(self):
        records = jsonl(self.out / 'closure_records.jsonl')
        for path in REQUEST:
            names = sorted(doc_at(path)['functions'])
            src = read_zip_lua(path)
            _names, lua, v2, _ = fidelity._scan(path, src)
            want = {'lua_inventory_sha256': fidelity.inv_hash(lua),
                    'v2_inventory_sha256': fidelity.inv_hash(v2),
                    'correspondences': sum(len(v2[n]['body'])
                                           for n in names),
                    'mismatches': 0}
            rec = next(r for r in records
                       if r['id'].startswith(path + '#')
                       and r['obligation'] == 'O-FIDELITY')
            with self.subTest(path=path):
                self.assertEqual(rec['representations'][0]['payload'], want)
                self.assertEqual(rec['representations'][0]['identity'][
                    'script_sha256'], hashlib.sha256(
                        src.encode('utf-8')).hexdigest())

    def test_review_probes(self):
        for name, path, old, new in PROBES:
            src = read_zip_lua(path)
            names = (DOMAIN_FNS if path == DOMAIN_PATH
                     else sorted(doc(path)['functions']))
            with self.subTest(probe=name):
                self.assertIn(old, src)
                self.assertIsNotNone(report(src, doc(path), names))
                self.assertIsNone(report(src.replace(old, new, 1),
                                         doc(path), names))

    def test_top_level_scope_negatives(self):
        path = 'script/c11125718.lua'
        src = read_zip_lua(path)
        names = sorted(doc(path)['functions'])
        cases = [('erase_initial_effect',
                  src + chr(13) + chr(10) + 'c11125718.initial_effect=nil'
                  + chr(13) + chr(10)),
                 ('conditional_definition',
                  'if false then' + chr(13) + chr(10) + src + chr(13)
                  + chr(10) + 'end' + chr(13) + chr(10))]

        for name, changed in cases:
            with self.subTest(probe=name):
                self.assertIsNotNone(report(src, doc(path), names))
                self.assertIsNone(report(changed, doc(path), names))
                self.assertIsNone(fidelity._scan(path, changed)[3])
                self.assertIsNotNone(fidelity._scan(path, src)[3])

    def test_verifier_main_green(self):
        old = sys.argv
        try:
            sys.argv = ['verify_closure_fidelity.py', str(self.out)]
            self.assertEqual(fidelity.main(), 0)
        finally:
            sys.argv = old

    def test_records_are_canonical_json(self):
        for name in ('closure_records.jsonl', 'closure_cards.jsonl'):
            text = (self.out / name).read_text(encoding='utf-8')
            for line in text.splitlines():
                obj = json.loads(line)
                self.assertEqual(json.dumps(obj, ensure_ascii=False,
                                            sort_keys=True), line)


if __name__ == '__main__':
    unittest.main()
