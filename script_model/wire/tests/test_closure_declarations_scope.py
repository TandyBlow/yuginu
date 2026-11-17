# -*- coding: utf-8 -*-
"""声明槽绑定：同名局部变量复用后，SetType 不能跨绑定借用。

两处都是真源码里出现过的形态：

1. 同名 `local e1=Effect.CreateEffect(c)` 在两个分支里各出现一次（行 64 / 73）；
2. 同一个 `if` 里，循环体内一个 `e1`、循环后面又一个 `e1`（`c29265962.lua` 实录）。

判据：在**每个使用点**上各自算「最近且词法可见」的创建点，再比较是不是同一条；
只按行号取最近创建会跨分支借，而把不可见的创建从候选里删掉又会让最近值塌陷。
"""
import pathlib
import sys
import unittest

WIRE = pathlib.Path(__file__).resolve().parents[2] / 'wire'
if str(WIRE) not in sys.path:
    sys.path.insert(0, str(WIRE))

from script_model.wire import closure_declarations as cd  # noqa: E402

PATH = 'script/x.lua'
FN = 'x.atkop'
BASE = f'/functions/{FN}/body/body/1/branches/0/body/body'


def row(ptr, span, method, recv='e1'):
    return {'path': PATH, 'ptr': ptr, 'span': span, 'function': FN,
            'callee': {'form': 'field', 'receiver_lexical': recv,
                       'method': method}}


def rows_of(*entries):
    return {(entry['path'], entry['ptr']): entry for entry in entries}


CREATED = {  # 两个分支各自 `local e1=Effect.CreateEffect(c)`
    f'{BASE}/1': {'targets': [{'id': 'e1'}]},
    f'{BASE}/9/branches/0/body/body/1': {'targets': [{'id': 'e1'}]},
}


class BindingScopeTests(unittest.TestCase):
    def setUp(self):
        self._orig = cd.closure_v2.try_node
        cd.closure_v2.try_node = lambda path, ptr: CREATED.get(ptr)
        self.first = row(f'{BASE}/1/values/0', 64, 'CreateEffect', 'Effect')
        self.first_type = row(f'{BASE}/2/expr', 65, 'SetType')
        self.second = row(f'{BASE}/9/branches/0/body/body/1/values/0', 73,
                          'CreateEffect', 'Effect')
        self.second_type = row(f'{BASE}/9/branches/0/body/body/2/expr', 74,
                               'SetType')
        self.rows = rows_of(self.first, self.first_type, self.second,
                            self.second_type)

    def tearDown(self):
        cd.closure_v2.try_node = self._orig

    def test_two_bindings_are_separated(self):
        spans = cd._binding_spans(PATH, FN, 'e1', self.rows)
        self.assertEqual([ptr for _span, ptr in spans],
                         [self.first['ptr'], self.second['ptr']])

    def test_second_settype_belongs_to_second_binding(self):
        spans = cd._binding_spans(PATH, FN, 'e1', self.rows)
        self.assertTrue(cd._same_binding(self.second_type, self.second, spans))
        self.assertFalse(cd._same_binding(self.first_type, self.second, spans))
        self.assertTrue(cd._same_binding(self.first_type, self.first, spans))

    def test_nearest_visible_binding_at_use_point(self):
        spans = cd._binding_spans(PATH, FN, 'e1', self.rows)
        self.assertEqual(cd._binding_at(spans, self.first_type['ptr'], 65),
                         self.first['ptr'])
        self.assertEqual(cd._binding_at(spans, self.second_type['ptr'], 74),
                         self.second['ptr'])
        self.assertIsNone(cd._binding_at(spans, f'{BASE}/2/expr', 63))

    def test_rows_without_span_are_not_borrowed(self):
        anonymous = row(f'{BASE}/2/expr', 0, 'SetType')
        spans = cd._binding_spans(PATH, FN, 'e1', self.rows)
        self.assertFalse(cd._same_binding(anonymous, self.first_type, spans))


if __name__ == '__main__':
    unittest.main()
