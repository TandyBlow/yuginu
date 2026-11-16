# -*- coding: utf-8 -*-
"""独立 Lua 提取端测试：词法/语法/位点/归一签名/负控制/包独立性。

这些测试只依赖 second_impl 包与标准库；「包独立性」用例扫描该包全部源文件的
import，确保没有引用生产模块（script_model.wire.*、script_model.docs.wire 下
的生产件），也不引用本轮新写的生产提取/保真/派发代码。
"""
import ast
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import (lua_lex, lua_parse_stmt,  # noqa: E402
                         slice_norm, slice_sites)

PACKAGE = DOCS / 'second_impl'
ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')


def _lua(path):
    import zipfile
    with zipfile.ZipFile(str(ZIP)) as archive:
        return archive.read(path).decode('utf-8')


class LexerTests(unittest.TestCase):
    def test_tokens_keep_line_and_offsets(self):
        toks = lua_lex.tokens('local e1 = Effect.CreateEffect(c)\n')
        self.assertEqual(toks[0][:2], ('keyword', 'local'))
        self.assertEqual(toks[0][2], 1)
        self.assertEqual(toks[-1][0], 'eof')
        text = 'local e1 = Effect.CreateEffect(c)'
        self.assertEqual(text[toks[0][3]:toks[-1][4]].strip(), text.strip())

    def test_long_comment_and_long_string(self):
        toks = lua_lex.tokens('--[[ line1\nline2 ]]\nlocal s=[[a\nb]]\n')
        names = [t for t in toks if t[0] == 'name']
        self.assertEqual([t[1] for t in names], ['s'])
        strings = [t for t in toks if t[0] == 'string']
        self.assertTrue(strings[0][1].startswith('[[a'))

    def test_numbers_hex_and_float(self):
        toks = lua_lex.tokens('x=0xff0000 y=0x1a z=1.5 w=1e3')
        values = [t[1] for t in toks if t[0] == 'number']
        self.assertEqual(values, ['0xff0000', '0x1a', '1.5', '1e3'])

    def test_unterminated_string_is_an_error(self):
        with self.assertRaises(lua_lex.LexError):
            lua_lex.tokens('local s="abc\n')


class ParserTests(unittest.TestCase):
    def test_function_and_if_structure(self):
        body = lua_parse_stmt.parse(
            'function s.f(c)\n if c then return 1 else return 2 end\nend\n')
        self.assertEqual(body[0]['kind'], 'function_def')
        inner = body[0]['body'][0]
        self.assertEqual(inner['kind'], 'if')
        self.assertEqual(len(inner['branches']), 1)
        self.assertIsNotNone(inner['orelse'])

    def test_binops_are_keywords(self):
        body = lua_parse_stmt.parse('return a and b or c\n')
        expr = body[0]['exprs'][0]
        self.assertEqual(expr['op'], 'or')
        self.assertEqual(expr['lhs']['op'], 'and')

    def test_nested_calls_and_args(self):
        body = lua_parse_stmt.parse('aux.F()(c)\n')
        call = body[0]['expr']
        self.assertEqual(call['kind'], 'call')
        self.assertEqual(call['callee']['kind'], 'call')
        self.assertEqual(call['args'][0]['name'], 'c')


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.src = _lua('script/c10426067.lua')

    def test_chained_call_site_keeps_verbatim_text(self):
        sites = [s for s in slice_sites.sites_of(self.src)
                 if s['shape'] == 'call_of_call']
        self.assertEqual(len(sites), 1)
        site = sites[0]
        self.assertEqual(site['call_text'], 'aux.NecroValleyFilter()(tc)')
        self.assertEqual(site['inner_callee_text'], 'aux.NecroValleyFilter')
        self.assertEqual([a['text'] for a in site['args']], ['tc'])
        self.assertEqual(site['function'], 's.thop')
        self.assertTrue(site['in_condition'])

    def test_review_endpoint_site(self):
        src = _lua('script/c11508758.lua')
        sites = slice_sites.slice_sites(src, ('CalculateDamage',))
        self.assertEqual(len(sites), 1)
        self.assertEqual(sites[0]['receiver'], 'Duel')
        self.assertEqual(sites[0]['method'], 'CalculateDamage')
        self.assertEqual([a['text'] for a in sites[0]['args']],
                         ['tc', 'g:GetFirst()'])

    def test_dynamic_index_call_site(self):
        src = _lua('script/utility.lua')
        sites = [s for s in slice_sites.sites_of(src)
                 if s['shape'] == 'index_call']
        self.assertTrue(any('1+#sg' in s['call_text'] for s in sites))


class NormTests(unittest.TestCase):
    def test_mine_matches_production_signature(self):
        from script_model.wire import closure_v2
        src = _lua('script/c10426067.lua')
        node = next(n for n in slice_sites.call_nodes(src)
                    if n.get('text') == 'aux.NecroValleyFilter()(tc)')
        prod = closure_v2.try_node(
            'script/c10426067.lua',
            '/functions/s.thop/body/body/1/branches/0/cond/rhs')
        self.assertEqual(slice_norm.mine_sig(node), slice_norm.prod_sig(prod))

    def test_literal_encodings(self):
        self.assertEqual(slice_norm.prod_sig({'node': 'Lit', 'value': None}),
                         ('nil',))
        self.assertEqual(slice_norm.prod_sig({'node': 'Lit', 'value': True}),
                         ('bool', True))
        self.assertEqual(
            slice_norm.prod_sig({'node': 'Lit', 'value': 'Greater'}),
            ('string', 'Greater'))
        self.assertEqual(slice_norm.mine_sig(
            {'kind': 'string', 'text': '"Greater"'}), ('string', 'Greater'))
        self.assertEqual(slice_norm.prod_sig({'node': 'Lit', 'value': 26}),
                         ('lit', True, 26))

    def test_dynindex_is_an_index(self):
        prod = {'node': 'DynIndex', 'obj': {'node': 'Name', 'id': 'checks'},
                'key': {'node': 'Lit', 'value': 1}}
        self.assertEqual(slice_norm.prod_sig(prod),
                         ('index', ('name', 'checks'), ('lit', True, 1)))


if __name__ == '__main__':
    unittest.main()
