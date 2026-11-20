# -*- coding: utf-8 -*-
"""closure 试点产物测试：正控制四件全绿 + 键守恒/独立折叠负例。

artifacts 一次构建到 script_model/_out/closure_tests（构建走生产 run()），
随后所有判定只读产物；负例=对合法产物做 JSON 指针级篡改，判据必须红。
"""
import contextlib
import copy
import io
import json
import pathlib
import shutil
import sys
import unittest

from ..closure_run import run

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
OUT = pathlib.Path(__file__).resolve().parents[2] / '_out/closure_tests/p1'
sys.path.insert(0, str(DOCS))

import verify_closure_independent as independent  # noqa: E402
import verify_closure_rows as rows  # noqa: E402

ARTIFACTS = ('closure_records.jsonl', 'closure_cards.jsonl',
             'closure_run.json')


def _jsonl(path):
    return [json.loads(line) for line in path.read_text(
        encoding='utf-8').splitlines() if line]


def _write_jsonl(path, records):
    path.write_text('\n'.join(json.dumps(r, ensure_ascii=False,
                                         sort_keys=True) for r in records)
                    + '\n', encoding='utf-8', newline='\n')


def _stale():
    if not all((OUT / name).is_file() for name in ARTIFACTS):
        return True
    newest = max(p.stat().st_mtime for p in
                 (pathlib.Path(__file__).resolve().parents[1]).glob(
                     'closure_*.py'))
    oldest = min((OUT / name).stat().st_mtime for name in ARTIFACTS)
    return oldest < newest


def build_artifacts():
    if _stale():
        shutil.rmtree(OUT, ignore_errors=True)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        code = run(str(OUT))
        if code != 0:
            raise RuntimeError(f'closure pilot exit={code}')
    return OUT


class ClosurePilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = build_artifacts()
        cls.original = {name: (cls.out / name).read_bytes()
                        for name in ARTIFACTS}

    def setUp(self):
        self.tmp = pathlib.Path(__file__).resolve().parents[2] / \
            '_out/closure_tests/mutation'
        shutil.rmtree(self.tmp, ignore_errors=True)
        self.tmp.mkdir(parents=True)
        for name in ARTIFACTS:
            (self.tmp / name).write_bytes(self.original[name])
        self.records = _jsonl(self.tmp / 'closure_records.jsonl')
        self.cards = _jsonl(self.tmp / 'closure_cards.jsonl')
        self.run = json.loads((self.tmp / 'closure_run.json').read_text(
            encoding='utf-8'))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self):
        _write_jsonl(self.tmp / 'closure_records.jsonl', self.records)
        _write_jsonl(self.tmp / 'closure_cards.jsonl', self.cards)
        (self.tmp / 'closure_run.json').write_text(
            json.dumps(self.run, ensure_ascii=False, sort_keys=True),
            encoding='utf-8', newline='\n')

    def _expect_rows_red(self):
        self._write()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rows.main(self.tmp), 1)

    def _expect_independent_red(self):
        self._write()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(independent.main(self.tmp), 1)

    def test_positive_controls(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rows.main(self.out), 0)
            self.assertEqual(independent.main(self.out), 0)
        self.assertEqual(len([c for c in self.cards if c['scope'] == 'root']),
                         8)
        self.assertTrue(all(c['translation_status'] == 'closed'
                            for c in self.cards))

    def test_rows_duplicate_claim(self):
        self.records.append(copy.deepcopy(self.records[0]))
        self._expect_rows_red()

    def test_rows_invented_key(self):
        self.records[0]['id'] = 'script/c11125718.lua#/functions/x#O-IDENT'
        self._expect_rows_red()

    def test_rows_base_key_claimed(self):
        base = _jsonl(pathlib.Path(DOCS) / 'closure_contract/'
                      'domain_roster.jsonl')
        base_id = next(r['id'] for r in base
                       if r.get('section') == 'root_base')
        self.records[0]['id'] = base_id
        self._expect_rows_red()

    def test_rows_missing_record(self):
        self.records.pop()
        self._expect_rows_red()

    def test_rows_dep_out_of_omega(self):
        self.records[0]['deps'] = [{'kind': 'instance', 'key': 'nope',
                                    'domain_ref': None, 'primitive_id': None}]
        self._expect_rows_red()

    def test_rows_exemption_without_basis(self):
        self.records[0]['claim'] = 'not_applicable'
        self.records[0]['basis_id'] = None
        self._expect_rows_red()

    def test_rows_fold_tamper(self):
        self.cards[0]['claimed'] -= 1
        self._expect_rows_red()

    def test_rows_domain_row_dropped(self):
        self.cards = [c for c in self.cards if c['scope'] != 'domain'][:-1]
        self._expect_rows_red()

    def _base_item(self, kind):
        for card in self.cards:
            for item in card.get('base_verified') or []:
                if item['kind'] == kind:
                    return item
        raise AssertionError(f'no base item {kind}')

    def test_rows_base_atom_tamper(self):
        self._base_item('atom_ref')['atom']['script_sha256'] = '0' * 64
        self._expect_rows_red()

    def test_rows_base_exemption_basis(self):
        self._base_item('exemption')['basis_id'] = 'EX-MADE-UP'
        self._expect_rows_red()

    def test_rows_base_ledger_text(self):
        self._base_item('exemption')['ledger_basis'] = 'tampered'
        self._expect_rows_red()

    def test_independent_root_status(self):
        root = next(c for c in self.cards if c['scope'] == 'root')
        root['translation_status'] = 'audit_failed'
        self._expect_independent_red()

    def test_independent_supported_domains(self):
        root = next(c for c in self.cards if c['scope'] == 'root'
                    and c['supported_domains'])
        root['supported_domains'] = []
        self._expect_independent_red()

    def test_independent_run_counts(self):
        self.run['counts']['cards_closed'] -= 1
        self._expect_independent_red()

    def test_independent_provenance_leak(self):
        self.records[0]['provenance'] = 'source_db'
        self._expect_independent_red()


if __name__ == '__main__':
    unittest.main()
