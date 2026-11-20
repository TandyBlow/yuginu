# -*- coding: utf-8 -*-
"""别名与接收者身份测试：IR-ALIAS 依据、IR-LOCAL-QUERY/CHAIN 的合同返回角色、
IR-LIB-NS/TABLE 的命名空间与遮蔽判定。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import records_alias as ra  # noqa: E402

SRC = '''function s.con(e,tp)
\tlocal c=e:GetHandler()
\tlocal g=Duel.SelectMatchingCard(tp,nil,tp,LOCATION_DECK,0,1,1,nil)
\tlocal q=c:GetEquipGroup()
\tif c:IsFaceup() then
\t\treturn true
\tend
\treturn Auxiliary.AND(g,tp)
end
function s.param(e,tp)
	local p=tp
	local k=1
	return p, k
end
function s.chain(e,tp)
\treturn e:GetHandler():IsFaceup()
end
function s.lib(e,tp)
\tlocal bit=0
\treturn bit.band(1,2), getmetatable(e)
end
function s.fieldcall(c,tp)
\treturn c.mat_check(tp)
end
'''


def ident(ptr, chain, rule, recv, **payload):
    body = {'chain': chain, 'rule_id': rule, 'recv_kind': recv}
    body.update(payload)
    return {'id': 'i' + ptr, 'obligation': 'O-IDENT',
            'evidence': {'source_ptr': ptr},
            'representations': [{'payload': body}]}


class AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        view = fpc.load_view(SRC)
        cls.statements = view['statements']
        cls.top = view['top']
        cls.functions = view['functions']
        cls.returns = ra.primitive_returns()

    def check(self, record):
        return ra.check_alias('p', record, self.statements, self.top,
                              self.functions, self.returns)

    def test_alias_parameter_grounding(self):
        record = ident('/functions/s.con/body/body/1/values/0/args/0',
                       ['/functions/s.con',
                        '/functions/s.con/body/body/1/values/0/args/0'],
                       'IR-ALIAS', 'Param')
        row = self.check(record)
        # 声称「来自参数」——源码参数表就能判，不需要引擎类型
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['grounding'], 'parameter')
        self.assertEqual(row['value_proof'], 'parameter tp')

    def test_alias_local_grounding(self):
        record = ident('/functions/s.con/body/body/3/cond',
                       ['/functions/s.con',
                        '/functions/s.con/body/body/3/branches/0/cond'],
                       'IR-ALIAS', 'Param')
        row = self.check(record)
        # `Param` 只是「由参数/别名提供」的说法，不等于种类证明 → 未判
        self.assertEqual(row['status'], 'receiver_grounded_only')
        self.assertEqual(row['grounding'], 'local')
        self.assertEqual(row['reason'], 'alias_binding_kind_not_proven')

    def test_alias_of_parameter_local_agrees(self):
        record = ident('/functions/s.param/body/body/2/exprs/0',
                       ['/functions/s.param',
                        '/functions/s.param/body/body/2/exprs/0'],
                       'IR-ALIAS', 'Param')
        row = self.check(record)
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['grounding'], 'local_alias_of_parameter')

    def test_alias_bound_to_literal_differs(self):
        record = ident('/functions/s.param/body/body/2/exprs/1',
                       ['/functions/s.param',
                        '/functions/s.param/body/body/2/exprs/1'],
                       'IR-ALIAS', 'Param')
        row = self.check(record)
        self.assertEqual(row['status'], 'recv_kind_differs')
        self.assertEqual(row['reason'], 'alias_binding_is_a_literal')

    def test_alias_unbound_receiver_differs(self):
        record = ident('/functions/s.con/body/body/1/values/0',
                       ['/functions/s.con',
                        '/functions/s.con/body/body/1/values/0/callee/obj'],
                       'IR-ALIAS', 'Param')
        self.assertEqual(self.check(record)['status'], 'receiver_unbound')

    def test_alias_field_call_receiver_is_base_parameter(self):
        record = ident('/functions/s.fieldcall/body/body/0/values/0',
                       ['/functions/s.fieldcall',
                        '/functions/s.fieldcall/body/body/0/values/0'],
                       'IR-ALIAS', 'Param')
        row = self.check(record)
        self.assertEqual(row['status'], 'agrees')
        self.assertEqual(row['grounding'], 'parameter')

    def test_local_query_uses_contract_return_role(self):
        record = ident('/functions/s.con/body/body/4/cond',
                       ['/functions/s.con/body/body/1/values/0'],
                       'IR-LOCAL-QUERY', 'Group')
        self.assertEqual(self.check(record)['status'], 'agrees')

    def test_local_query_endpoint_outside_contract_is_unjudged(self):
        record = ident('/functions/s.con/body/body/4/cond',
                       ['/functions/s.con/body/body/2/values/0'],
                       'IR-LOCAL-QUERY', 'Group')
        self.assertEqual(self.check(record)['status'],
                         'endpoint_not_in_contract')

    def test_chain_recv_uses_contract_return_role(self):
        record = ident('/functions/s.chain/body/body/0/exprs/0',
                       ['/functions/s.chain/body/body/0/exprs/0/obj',
                        '/functions/s.chain/body/body/0/exprs/0'],
                       'IR-CHAIN-RECV', 'Card')
        self.assertEqual(self.check(record)['status'], 'agrees')

    def test_library_namespace_agrees_when_unshadowed(self):
        record = ident('/functions/s.con/body/body/4/exprs/0',
                       ['/functions/s.con/body/body/4/exprs/0'],
                       'IR-LIB-NS', 'Auxiliary')
        self.assertEqual(self.check(record)['status'], 'agrees')

    def test_library_namespace_shadowed_local_differs(self):
        record = ident('/functions/s.lib/body/body/1/exprs/0',
                       ['/functions/s.lib/body/body/1/exprs/0'],
                       'IR-LIB-TABLE', 'Table')
        row = self.check(record)
        self.assertEqual(row['status'], 'receiver_kind_differs')
        self.assertTrue(row['shadowed'])

    def test_bare_global_engine_namespace(self):
        record = ident('/functions/s.lib/body/body/1/exprs/1',
                       ['/functions/s.lib/body/body/1/exprs/1'],
                       'IR-LIB-NS', 'EngineNS')
        self.assertEqual(self.check(record)['status'], 'agrees')


if __name__ == '__main__':
    unittest.main()
