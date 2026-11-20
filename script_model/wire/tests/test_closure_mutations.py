# -*- coding: utf-8 -*-
"""closure 记录级突变：20 项语义负例必须被独立回放判据拒收。

负例=合法产物 + 单点 JSON 指针篡改（不带产物 SHA 重封），回放器逐条
独立重推（载荷/依赖/来源）后必须 exit 1；正控制（原样）必须 exit 0。
"""
import contextlib
import io
import json
import pathlib
import shutil
import sys
import unittest

from .test_closure_records import ARTIFACTS, build_artifacts

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
sys.path.insert(0, str(DOCS))

import verify_closure_payloads as payloads  # noqa: E402
import verify_closure_replay as replay  # noqa: E402


def _jsonl(path):
    return [json.loads(line) for line in path.read_text(
        encoding='utf-8').splitlines() if line]


def _first(records, kind):
    for rec in records:
        for rep in rec['representations']:
            if rep['kind'] == kind:
                return rec, rep
    raise AssertionError(f'no record with {kind}')


def _payload(records, kind):
    return _first(records, kind)


class ClosureReplayMutationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = build_artifacts()
        cls.base = replay.context(payloads)
        cls.original = {name: (cls.out / name).read_bytes()
                        for name in ARTIFACTS}
        cls.work = pathlib.Path(__file__).resolve().parents[2] / \
            '_out/closure_tests/replay'

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def setUp(self):
        shutil.rmtree(self.work, ignore_errors=True)
        self.work.mkdir(parents=True)
        self.records = _jsonl(self.out / 'closure_records.jsonl')
        for name in ARTIFACTS[1:]:
            (self.work / name).write_bytes(self.original[name])

    def _write(self):
        (self.work / 'closure_records.jsonl').write_text(
            '\n'.join(json.dumps(r, ensure_ascii=False, sort_keys=True)
                      for r in self.records) + '\n', encoding='utf-8',
            newline='\n')

    def _replay(self):
        self._write()
        with contextlib.redirect_stdout(io.StringIO()):
            return replay.main(self.work, self.base)

    def _expect_red(self, mutate):
        mutate(self.records)
        self.assertEqual(self._replay(), 1)

    def test_positive_control(self):
        self.assertEqual(self._replay(), 0)

    def test_struct_op(self):
        self._expect_red(lambda rs: _payload(rs, 'struct_slot')[1][
            'payload'].update(op='~='))

    def test_struct_literal(self):
        def mutate(rs):
            rec, rep = _first(rs, 'struct_slot')
            rep['payload']['literal'] = 999999
        self._expect_red(mutate)

    def test_identity_rule(self):
        self._expect_red(lambda rs: _payload(rs, 'identity_proof')[1][
            'payload'].update(rule_id='IR-MADE-UP'))

    def test_identity_chain(self):
        self._expect_red(lambda rs: _payload(rs, 'identity_proof')[1][
            'payload'].update(chain=['/functions/nope']))

    def test_dep_primitive(self):
        self._expect_red(lambda rs: _payload(rs, 'dep_record')[1][
            'payload']['target'].update(primitive_id='PC-MADE-UP'))

    def test_handler_params(self):
        self._expect_red(lambda rs: _payload(rs, 'handler_function')[1][
            'payload'].update(params=['x', 'y', 'z']))

    def test_code_payload(self):
        self._expect_red(lambda rs: _payload(rs, 'code_slot')[1][
            'payload'].update(code='EFFECT_DIVINE'))

    def test_limit_scope(self):
        self._expect_red(lambda rs: _payload(rs, 'limit_slot')[1][
            'payload']['scope_flags'].append('EFFECT_COUNT_CODE_TURN'))

    def test_duration_mask(self):
        self._expect_red(lambda rs: _payload(rs, 'duration_slot')[1][
            'payload']['mask_members'].append('RESET_PHASE'))

    def test_lifecycle_assembly(self):
        self._expect_red(lambda rs: _payload(rs, 'lifecycle_record')[1][
            'payload'].update(assembly=[]))

    def test_action_primitive(self):
        self._expect_red(lambda rs: _payload(rs, 'action_ref')[1][
            'payload'].update(primitive_id='PC-MADE-UP'))

    def test_decl_role(self):
        self._expect_red(lambda rs: _payload(rs, 'decl_slot')[1][
            'payload'].update(role='handler_cost'))

    def test_value_expression(self):
        self._expect_red(lambda rs: _payload(rs, 'value_expression')[1][
            'payload'].update(expr_kind='lit'))

    def test_evidence_ptr(self):
        self._expect_red(lambda rs: rs[0]['evidence'].update(
            source_ptr='/functions/nope'))

    def test_evidence_sha(self):
        self._expect_red(lambda rs: rs[0]['evidence'].update(
            source_sha256='0' * 64))

    def test_identity_object_sha(self):
        def mutate(rs):
            for rec in rs:
                if rec['representations'][0]['artifact'] == 'closure':
                    rec['representations'][0]['identity'][
                        'script_sha256'] = '0' * 64
                    return
        self._expect_red(mutate)

    def test_target_ref_sha(self):
        def mutate(rs):
            rec = next(r for r in rs if r['evidence']['target_refs'])
            rec['evidence']['target_refs'][0]['sha256'] = '0' * 64
        self._expect_red(mutate)

    def test_target_ref_ptr(self):
        def mutate(rs):
            rec = next(r for r in rs if r['evidence']['target_refs'])
            rec['evidence']['target_refs'][0]['ptr'] = '/functions/nope'
        self._expect_red(mutate)

    def test_dep_instance_out_of_omega(self):
        self._expect_red(lambda rs: rs[0].update(deps=[
            {'kind': 'instance', 'key': 'nope', 'domain_ref': None,
             'primitive_id': None}]))

    def test_dep_domain_unknown(self):
        self._expect_red(lambda rs: rs[0].update(deps=[
            {'kind': 'function_domain', 'key': None,
             'domain_ref': {'domain_id': 'Auxiliary.Nope'},
             'primitive_id': None}]))

    def test_dep_kind_unknown(self):
        self._expect_red(lambda rs: rs[0].update(deps=[
            {'kind': 'made_up', 'key': None, 'domain_ref': None,
             'primitive_id': None}]))


if __name__ == '__main__':
    unittest.main()
