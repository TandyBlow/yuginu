# -*- coding: utf-8 -*-
"""card_render / card_view 回归：可读形保真、缩进合法、逐脚本查看件要素齐全。"""
import json
import pathlib
import shutil
import unittest

from .. import card_view, card_render, closure_v2

WORK = pathlib.Path(__file__).resolve().parents[2] / '_out/closure_tests/view'


class RenderTests(unittest.TestCase):
    def test_expression_precedence_and_paren(self):
        node = {'node': 'BinOp', 'op': '*',
                'lhs': {'node': 'BinOp', 'op': '+',
                        'lhs': {'node': 'Name', 'id': 'a'},
                        'rhs': {'node': 'Lit', 'value': 1}},
                'rhs': {'node': 'Paren', 'expr': {'node': 'Lit', 'value': 2}}}
        self.assertEqual(card_render.expr(node), '(a + 1) * (2)')

    def test_literals(self):
        for value, want in ((None, 'nil'), (True, 'true'), (False, 'false'),
                            (3, '3'), ('x', '"x"')):
            with self.subTest(value=value):
                self.assertEqual(card_render.expr(
                    {'node': 'Lit', 'value': value}), want)

    def test_nested_block_indent_is_monotonic(self):
        doc = closure_v2.doc('script/c10000020.lua')
        text = card_render.function_text(
            'c10000020.atkop', doc['functions']['c10000020.atkop'])
        lines = text.splitlines()
        while_at = next(i for i, line in enumerate(lines)
                        if line.strip().startswith('while '))
        body = lines[while_at + 1]
        end = next(line for line in lines[while_at:] if line.strip() == 'end')
        self.assertEqual(len(body) - len(body.lstrip()),
                         len(lines[while_at]) - len(lines[while_at].lstrip())
                         + 2)
        self.assertTrue(end.startswith(' ' * (len(lines[while_at])
                                              - len(lines[while_at].lstrip()))))

    def test_while_source_line_is_marked(self):
        doc = closure_v2.doc('script/c10000020.lua')
        text = card_render.function_text(
            'c10000020.atkop', doc['functions']['c10000020.atkop'])
        self.assertIn('while tc do  -- L112', text)
        self.assertIn('local preatk = tc:GetAttack()  -- L113', text)


class ViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shutil.rmtree(WORK, ignore_errors=True)
        cls.cards = {'script/c11125718.lua', 'script/c10019086.lua'}
        cls.summary = card_view.view_cards(str(WORK), cls.cards)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(WORK, ignore_errors=True)

    def _text(self, path):
        return (WORK / (path.replace('/', '__') + '.md')).read_text(
            encoding='utf-8')

    def test_one_file_per_script(self):
        self.assertEqual(self.summary['scripts'], 2)
        self.assertEqual(sorted(p.name for p in WORK.iterdir()),
                         ['script__c10019086.lua.md',
                          'script__c11125718.lua.md'])

    def test_sections_present(self):
        text = self._text('script/c11125718.lua')
        for title in ('## 1. 原文', '## 2. 结构翻译', '## 3. 效果与属性装配',
                      '## 4. 义务账', '## 5. 依赖义务位点',
                      '## 6. 结构保真', '## 7. 剩余缺口'):
            with self.subTest(title=title):
                self.assertIn(title, text)

    def test_source_is_verbatim_and_numbered(self):
        text = self._text('script/c11125718.lua')
        self.assertIn('   2 function c11125718.initial_effect(c)', text)
        self.assertIn('   7 \tc:RegisterEffect(e1)', text.split('## 2')[0])

    def test_pilot_claim_column_shows_coverage(self):
        text = self._text('script/c11125718.lua')
        self.assertIn('试点闭合认领（该脚本）：17 条', text)

    def test_top_level_statement_rendered(self):
        text = self._text('script/c10019086.lua')
        self.assertIn('local s, id, o = GetID()  -- L2', text)

    def test_render_is_deterministic(self):
        first = self._text('script/c11125718.lua')
        card_view.view_cards(str(WORK), {'script/c11125718.lua'})
        self.assertEqual(first, self._text('script/c11125718.lua'))


if __name__ == '__main__':
    unittest.main()
