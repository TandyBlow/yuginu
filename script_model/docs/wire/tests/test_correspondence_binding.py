# -*- coding: utf-8 -*-
"""词法可见性：同块先后、祖先块先后、兄弟块、多绑定歧义。"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import correspondence_binding as binding  # noqa: E402

BLOCK = '/functions/f/body'
CALL = BLOCK + '/body/4/expr'


def item(name, index, slot=0, function='f'):
    return {'name': name, 'function': function,
            'value_ptr': f'{BLOCK}/body/{index}/values/{slot}'}


class PositionTests(unittest.TestCase):

    def test_positions(self):
        self.assertEqual(binding.stmt_pos(CALL), (BLOCK, 4))
        self.assertEqual(binding.value_pos(item('e', 2)['value_ptr']),
                         (BLOCK, 2))

    def test_same_block_order(self):
        self.assertTrue(binding.visible(BLOCK, 2, BLOCK, 4))
        self.assertFalse(binding.visible(BLOCK, 4, BLOCK, 4))
        self.assertFalse(binding.visible(BLOCK, 5, BLOCK, 4))

    def test_ancestor_block_order(self):
        inner = BLOCK + '/body/3/branches/0/body'
        self.assertTrue(binding.visible(BLOCK, 1, inner, 2))
        self.assertFalse(binding.visible(BLOCK, 3, inner, 2))
        self.assertFalse(binding.visible(inner, 0, BLOCK, 4))

    def test_unique_binding(self):
        defs = {('f', 'e'): [item('e', 1), item('e', 2)]}
        found, reason = binding.unique_binding(defs, 'f', 'e', CALL)
        self.assertIsNone(found)
        self.assertEqual(reason, 'ambiguous')

    def test_binding_none(self):
        found, reason = binding.unique_binding({}, 'f', 'e', CALL)
        self.assertIsNone(found)
        self.assertEqual(reason, 'none')


if __name__ == '__main__':
    unittest.main()
