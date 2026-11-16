# -*- coding: utf-8 -*-
"""声明槽绑定：同名局部变量复用后，SetType 不能跨绑定借用。"""
import pathlib
import sys
import unittest

WIRE = pathlib.Path(__file__).resolve().parents[2] / 'wire'
if str(WIRE) not in sys.path:
    sys.path.insert(0, str(WIRE))

from script_model.wire import closure_declarations as cd  # noqa: E402

PATH = 'script/x.lua'
FN = 'x.atkop'


def row(ptr, span, method, recv='e1'):
    return {'path': PATH, 'ptr': ptr, 'span': span, 'function': FN,
            'callee': {'form': 'field', 'receiver_lexical': recv,
                       'method': method}}


def rows_of(*entries):
    return {(entry['path'], entry['ptr']): entry for entry in entries}


CREATED = {  # 两个分支各自 `local e1=Effect.CreateEffect(c)`
    '/functions/x.atkop/body/body/1/branches/0/body/body/1': {'targets': [{'id': 'e1'}]},
    '/functions/x.atkop/body/body/1/branches/0/body/body/9/branches/0/body/body/1': {'targets': [{'id': 'e1'}]},
}


class BindingScopeTests(unittest.TestCase):
    def setUp(self):
        self._orig = cd.closure_v2.try_node
        cd.closure_v2.try_node = lambda path, ptr: CREATED.get(ptr)
        self.rows = rows_of(
            row(f'/functions/{FN}/body/body/1/branches/0/body/body/1/values/0',
                64, 'CreateEffect', 'Effect'),
            row(f'/functions/{FN}/body/body/1/branches/0/body/body/2/expr',
                65, 'SetType'),
            row(f'/functions/{FN}/body/body/1/branches/0/body/body/9/branches/0/'
                'body/body/1/values/0', 73, 'CreateEffect', 'Effect'),
            row(f'/functions/{FN}/body/body/1/branches/0/body/body/9/branches/0/'
                'body/body/2/expr', 74, 'SetType'))

    def tearDown(self):
        cd.closure_v2.try_node = self._orig

    def test_two_bindings_are_separated(self):
        spans = cd._binding_spans(PATH, FN, 'e1', self.rows)
        self.assertEqual(spans, [64, 73])

    def test_second_settype_belongs_to_second_binding(self):
        first = self.rows[(PATH, f'/functions/{FN}/body/body/1/branches/0/'
                                 'body/body/2/expr')]
        second = self.rows[(PATH, f'/functions/{FN}/body/body/1/branches/0/'
                                  'body/body/9/branches/0/body/body/2/expr')]
        other = second
        spans = [64, 73]
        self.assertTrue(cd._same_binding(second, other, PATH, FN, 'e1', spans))
        self.assertFalse(cd._same_binding(first, other, PATH, FN, 'e1', spans))

    def test_nearest_binding_before_use_point(self):
        self.assertEqual(cd._nearest_binding([64, 73], 66), 64)
        self.assertEqual(cd._nearest_binding([64, 73], 75), 73)
        self.assertIsNone(cd._nearest_binding([64, 73], 63))

    def test_rows_without_span_are_not_borrowed(self):
        anonymous = row(f'/functions/{FN}/body/body/1/branches/0/body/body/2/expr',
                        0, 'SetType')
        self.assertFalse(cd._same_binding(
            anonymous, self.rows[(PATH, f'/functions/{FN}/body/body/1/branches/0/'
                                        'body/body/2/expr')],
            PATH, FN, 'e1', [64, 73]))


if __name__ == '__main__':
    unittest.main()
