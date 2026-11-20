# -*- coding: utf-8 -*-
"""表达式内容切片测试：签名口径、多重集边界、负控制真实性。

重点固定两件事：
1. 口径：实参表达式进签名、表字面量按条目数、常量拼写不进签名；
2. 边界：本片比较的是**多重集**，语句/表达式先后次序不影响摘要——这是被记录在
   报告里的限制，也必须被测试固定，否则「全池一致」会被误读成次序也验过了。
"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import lua_parse_stmt, slice_exprs, slice_norm  # noqa: E402
from slice_stage import exprs_stage  # noqa: E402

SRC = '''function s.op(e,tp)
\tlocal g=Duel.GetMatchingGroup(s.filter,tp,LOCATION_DECK,0,nil,e)
\tif #g>0 then
\t\te:SetHintTiming(0,TIMING_MAIN_END)
\t\tDuel.SendtoGrave(g,REASON_EFFECT)
\tend
\te:SetLabelObject(nil)
\taux.SelectFromOptions(tp,{s.a},{s.b})
end
s.filter=function(c,e) return c:IsSetCard(0x1) end
'''


class ExprSigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = SRC
        cls.sigs = slice_exprs.function_sigs(SRC)

    def test_arguments_are_part_of_signature(self):
        texts = [repr(s) for s in self.sigs['s.op']]
        self.assertTrue(any("'GetMatchingGroup'" in t and
                            "('name', 'e')" in t for t in texts), texts)
        self.assertTrue(any("'SendtoGrave'" in t for t in texts))

    def test_table_literal_counts_as_argument(self):
        table_sig = ('call', ('field', ('name', 'aux'), 'SelectFromOptions'),
                     (('name', 'tp'), ('table', 1), ('table', 1)))
        self.assertIn(table_sig, self.sigs['s.op'])

    def test_hex_and_decimal_spelling_collapse(self):
        self.assertEqual(slice_norm.mine_sig(
            {'kind': 'number', 'value': '0x1'}), ('lit', True, 1))
        self.assertEqual(slice_norm.prod_sig({'node': 'Lit', 'value': 1}),
                         ('lit', True, 1))

    def test_production_table_lit_and_function_lit_are_normalized(self):
        self.assertEqual(slice_norm.prod_sig(
            {'node': 'TableLit', 'entries': [{}, {}]}), ('table', 2))
        self.assertEqual(slice_norm.prod_sig(
            {'node': 'FunctionLit', 'params': ['a']}), ('function', ('a',)))

    def test_multiset_is_order_insensitive_by_design(self):
        """同一多重集、不同次序 → 摘要相同（本片不验次序，报告里已声明）。"""
        left = [('call', ('name', 'f'), (('name', 'a'),)),
                ('call', ('name', 'g'), ())]
        right = list(reversed(left))
        self.assertEqual(slice_exprs.digest(left), slice_exprs.digest(right))
        self.assertNotEqual(slice_exprs.digest(left),
                            slice_exprs.digest([('call', ('name', 'f'),
                                                 (('name', 'b'),)),
                                                ('call', ('name', 'g'), ())]))

    def test_digest_counts_calls(self):
        self.assertEqual(slice_exprs.digest(self.sigs['s.op'])['calls'],
                         len(self.sigs['s.op']))
        self.assertEqual(len(self.sigs['s.filter']), 1)


class ExprNegativeTests(unittest.TestCase):
    def docs(self):
        """构造一个与独立签名完全一致的生产文档（用独立签名反填生产节点）。"""
        return None

    def test_drop_argument_picks_call_with_arguments(self):
        sigs = slice_exprs.function_sigs(SRC)
        case = exprs_stage.negative_drop_argument(sigs)
        self.assertTrue(case.get('detected', True))
        self.assertNotEqual(case['before'], case['after'])
        self.assertEqual(case['index'], 0)

    def test_drop_argument_reports_false_without_arguments(self):
        case = exprs_stage.negative_drop_argument(
            {'s.x': [('invoke', ('name', 'c'), 'EnableReviveLimit', ())]})
        self.assertFalse(case['detected'])
        self.assertEqual(case['reason'], 'no_call_with_arguments')

    def test_negatives_change_digest_against_matching_production(self):
        """生产文档按独立签名反填时，注入错误必须让对账失败。"""
        sigs = slice_exprs.function_sigs(SRC)
        doc = {'functions': {'s.op': {'body': {'node': 'Block', 'body': [
            _prod_node(s) for s in sigs['s.op']]}}}}
        baseline = exprs_stage.compare_script(
            'script/x.lua', {'s.op': slice_exprs.digest(sigs['s.op'])}, doc)
        baseline_row = next(r for r in baseline if r['function'] == 's.op')
        self.assertTrue(baseline_row['digest_agree'])
        for factory in (exprs_stage.negative_swap_receiver,
                        exprs_stage.negative_invent_call):
            case = factory(sigs)
            digests = {k: slice_exprs.digest(v) for k, v in
                       case['mutated'].items()}
            rows = exprs_stage.compare_script('script/x.lua', digests, doc)
            row = next(r for r in rows if r['function'] == 's.op')
            self.assertFalse(row['digest_agree'], case['name'])


def _prod_node(sig):
    """把独立签名还原成等价的生产节点（只覆盖测试用到的形态）。"""
    kind = sig[0]
    if kind == 'call':
        return {'node': 'Call', 'callee': _prod_node(sig[1]),
                'args': [_prod_node(a) for a in sig[2]]}
    if kind == 'invoke':
        return {'node': 'Invoke', 'obj': _prod_node(sig[1]),
                'method': sig[2], 'args': [_prod_node(a) for a in sig[3]]}
    if kind == 'field':
        return {'node': 'Field', 'obj': _prod_node(sig[1]), 'name': sig[2]}
    if kind == 'name':
        return {'node': 'Name', 'id': sig[1]}
    if kind == 'lit':
        return {'node': 'Lit', 'value': sig[2]}
    if kind == 'table':
        return {'node': 'TableLit', 'entries': [{} for _ in range(sig[1])]}
    if kind == 'binop':
        return {'node': 'BinOp', 'op': sig[1], 'lhs': _prod_node(sig[2]),
                'rhs': _prod_node(sig[3])}
    if kind == 'unop':
        return {'node': 'UnOp', 'op': sig[1], 'operand': _prod_node(sig[2])}
    if kind == 'index':
        return {'node': 'Index', 'obj': _prod_node(sig[1]),
                'key': _prod_node(sig[2])}
    if kind == 'string':
        return {'node': 'Lit', 'value': sig[1]}
    if kind == 'bool':
        return {'node': 'Lit', 'value': sig[1]}
    if kind == 'nil':
        return {'node': 'Lit', 'value': None}
    raise AssertionError(f'unhandled signature: {sig}')


if __name__ == '__main__':
    unittest.main()
