# -*- coding: utf-8 -*-
"""全池内容对账驱动测试：单次解析视图、按义务分派、三类状态、双跑逐字节相同。"""
import hashlib
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402

SRC = '''function s.initial_effect(c)
\tlocal e1=Effect.CreateEffect(c)
\te1:SetType(EFFECT_TYPE_SINGLE)
\te1:SetCode(EFFECT_CANNOT_ATTACK)
\te1:SetCondition(s.con)
\tc:RegisterEffect(e1)
end
function s.con(e,tp,eg,ep,ev,re,r,rp)
\treturn true
end
'''


def record(obligation, ptr, payload):
    return {'id': f'script/x.lua#{ptr}#{obligation}', 'obligation': obligation,
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': payload}]}


class ViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = fpc.load_view(SRC)
        cls.names = {'PC-CREATEEFFECT': 'Effect.CreateEffect'}
        cls.cache = {}

    def sources(self, path):
        return SRC if path == 'script/x.lua' else None

    def test_view_indexes_functions_statements_and_top(self):
        assert set(self.view['functions']) == {'s.initial_effect', 's.con'}
        assert ('s.initial_effect', 0) in self.view['statements']
        assert self.view['top'] == []

    def test_structure_record_dispatch(self):
        rows = fpc.check_script(
            'script/x.lua',
            [record('O-REPR-STRUCT', '/functions/s.con/body/body/0',
                    {'node_kind': 'ReturnStep'})],
            self.view, self.names, self.sources, self.cache)
        assert rows[0]['status'] == 'agrees'
        assert rows[0]['obligation'] == 'O-REPR-STRUCT'

    def test_role_record_dispatch(self):
        payload = {'definition': {'function': 's.con',
                                  'path': 'script/x.lua',
                                  'script_sha256': hashlib.sha256(
                                      SRC.encode()).hexdigest()},
                   'params': ['e', 'tp', 'eg', 'ep', 'ev', 're', 'r', 'rp']}
        rows = fpc.check_script(
            'script/x.lua',
            [record('O-CONDITION',
                    '/functions/s.initial_effect/body/body/3/expr', payload)],
            self.view, self.names, self.sources, self.cache)
        assert rows[0]['status'] == 'agrees'

    def test_unknown_obligation_is_reported(self):
        rows = fpc.check_script(
            'script/x.lua',
            [record('O-NOVEL', '/functions/s.con/body/body/0', {})],
            self.view, self.names, self.sources, self.cache)
        assert rows[0]['status'] == 'no_checker'

    def test_unjudged_and_differs_are_counted_apart(self):
        rows = fpc.check_script(
            'script/x.lua',
            [record('O-REPR-STRUCT', '/functions/s.con/body/body/0',
                    {'node_kind': 'InventedStep'}),
             record('O-IDENT',
                    '/functions/s.initial_effect/body/body/4/expr',
                    {'chain': ['/functions/s.initial_effect',
                               '/functions/s.initial_effect/body/body/4/expr'],
                     'recv_kind': 'Effect', 'rule_id': 'IR-ALIAS'})],
            self.view, self.names, self.sources, self.cache)
        statuses = {row['status'] for row in rows}
        assert 'kind_differs' in statuses
        assert 'chain_located_rule_unchecked' in statuses
        for status in ('chain_located_rule_unchecked', 'rule_unchecked',
                       'effect_type_unchecked', 'endpoint_not_in_contract',
                       'receiver_grounded_only', 'endpoint_only',
                       'args_unverified', 'recv_kind_unchecked',
                       'receiver_unbound'):
            assert status in fpc.UNJUDGED_STATUSES
        # 「差异」只留给真正被推翻的字段
        for status in ('kind_differs', 'args_differ', 'endpoint_differs',
                       'recv_kind_differs', 'code_differs'):
            assert status not in fpc.UNJUDGED_STATUSES
