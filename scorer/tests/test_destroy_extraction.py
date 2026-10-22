#!/usr/bin/env python3
"""DESTROY 提取规则测试——数量局部提取/owner 不限侧/取对象/魔法·陷阱双类型。

背景：2026-10-22 复核发现（atom-contract v2 §13 补正）全池 2,875 个 DESTROY
实例 quantity 恒 1/1.0（创建点硬编码），「魔法·陷阱」scope 只落 TRAP，
"场上"不限侧误记 OPPONENT，取对象效果 is_targeting 恒 False。本批修复并锁定：
解析出的具体数量折进 base（占位不折，P48 口径）；数量=1 时与旧 flat 值逐位相同。
"""
import os
import sys
import unittest

_sys_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, _sys_dir)

from model.card import Card
from parser.atom_extractor._removal import _extract_removal
from parser.atom_extractor._destroy_atoms import _destroy_quantity


def _run(text, condition_text=''):
    atoms = []
    _extract_removal(atoms, text, False, Card(cid=0, cname='t'), condition_text)
    return [(a.type, a.base_value, a.quantity, a.is_targeting, a.target_owner.name) for a in atoms
            if a.type in ('DESTROY', 'DESTROY_MASS')]


def _spell_trap_scopes(text):
    from parser.scope_extractor import extract_scope
    scopes = extract_scope(text, Card(cid=0, cname='t'))
    return sorted(s.value for sg in scopes for s in sg if s.scope_type == 'CARD_TYPE')


class TestDestroyQuantity(unittest.TestCase):
    def test_selected_count_folded(self):
        self.assertEqual(_run('选场上2张魔法·陷阱卡破坏'), [('DESTROY', 4.0, 2, False, 'BOTH')])

    def test_postposed_count_folded(self):
        self.assertEqual(_run('破坏对方场上最多3张卡'), [('DESTROY', 6.0, 3, False, 'OPPONENT')])

    def test_cost_number_not_leaked(self):
        self.assertEqual(_run('把3张手卡送去墓地才能发动。选场上2张卡破坏'), [('DESTROY', 4.0, 2, False, 'BOTH')])

    def test_sentence_boundary_blocks_cost_number(self):
        # 代价子句的「2张」与破坏被句号隔断，不得折入
        self.assertEqual(_run('把2张手卡送去墓地才能发动。那只怪兽破坏'), [('DESTROY', 2.0, 1, False, 'OPPONENT')])

    def test_no_number_stays_flat(self):
        self.assertEqual(_run('那只怪兽破坏'), [('DESTROY', 2.0, 1, False, 'OPPONENT')])

    def test_mass_placeholder_not_folded(self):
        self.assertEqual(_run('场上的卡全部破坏'), [('DESTROY_MASS', 3.5, 3, False, 'BOTH')])


class TestDestroyOwnerAndTargeting(unittest.TestCase):
    def test_unrestricted_field_is_both(self):
        self.assertEqual(_run('选场上1张卡破坏')[0][4], 'BOTH')

    def test_opponent_side_kept(self):
        self.assertEqual(_run('对方场上的卡全部破坏')[0][4], 'OPPONENT')

    def test_own_side_kept(self):
        self.assertEqual(_run('自己场上的卡破坏')[0][4], 'OWN')

    def test_targeting_from_effect_text(self):
        self.assertTrue(_run('以对方场上1只怪兽为对象才能发动。那只怪兽破坏')[0][3])

    def test_targeting_from_condition_text(self):
        self.assertTrue(_run('那张卡破坏', condition_text='以对方场上1张卡为对象才能发动')[0][3])

    def test_non_targeting_default(self):
        self.assertFalse(_run('把对方场上盖放的1张卡破坏')[0][3])


class TestSpellTrapDualScope(unittest.TestCase):
    def test_fused_form_yields_both(self):
        self.assertEqual(_spell_trap_scopes('选场上1张魔法·陷阱卡破坏'), ['SPELL', 'TRAP'])

    def test_variant_separator_yield_both(self):
        self.assertEqual(_spell_trap_scopes('场上的魔法与陷阱卡全部破坏'), ['SPELL', 'TRAP'])

    def test_single_spell_unchanged(self):
        self.assertEqual(_spell_trap_scopes('选场上1张魔法卡破坏'), ['SPELL'])

    def test_monster_guard_unchanged(self):
        self.assertEqual(_spell_trap_scopes('选场上1只怪兽破坏'), ['MONSTER'])


if __name__ == '__main__':
    unittest.main()
