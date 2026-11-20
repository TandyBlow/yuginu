# -*- coding: utf-8 -*-
"""渲染件必须覆盖每条语句与函数头：否则「可查看」就是漏代码。"""
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import verify_render_coverage as cov  # noqa: E402
from script_model.wire import card_render  # noqa: E402

SOURCE = (
    'local s,id=GetID()\n'
    'c10000000.spchecks=aux.CreateChecks(Card.IsCode,{1,2})\n'
    'function s.f(e,tp)\n'
    '\tif e:GetHandler():IsFaceup() then\n'
    '\t\tDuel.Hint(HINT_SELECTMSG,tp,HINTMSG_ATOHAND)\n'
    '\tend\n'
    'end\n'
    'return s\n')


class RenderCoverageTests(unittest.TestCase):

    def test_function_header_carries_source_line(self):
        text = card_render.function_text(
            's.f', {'params': ['e'], 'span': 3,
                    'body': {'node': 'Block', 'body': []}})
        self.assertIn('function s.f(e)  -- L3', text)

    def test_missing_line_is_detected(self):
        marks, placeholders = cov.check_script(
            'script/x.lua', 'function s.f(e)  -- L3\n  <WeirdNode>  -- L4\nend')
        self.assertEqual(marks, {3, 4})
        self.assertEqual(dict(placeholders), {'WeirdNode': 1})

    def test_unknown_script_is_reported_not_silently_skipped(self):
        """不在冻结语料里的脚本渲染不出内容 → 必须报「缺行」，不能算覆盖。"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            archive = tmp / 'scripts.zip'
            with zipfile.ZipFile(archive, 'w') as sink:
                sink.writestr('script/x.lua', SOURCE)
            result = cov.run(tmp / 'out', zip_path=archive, heartbeat=0)
        self.assertEqual(result['scripts'], 1)
        self.assertGreater(result['missing_lines_total'], 0)

    def test_real_card_is_fully_covered(self):
        """真实卡（有 V2 文档）：每条语句与函数头都能在渲染件里找到行号。"""
        real = 'D:/software/MDPro3/Data/script.zip'
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            archive = tmp / 'scripts.zip'
            with zipfile.ZipFile(real) as source,                     zipfile.ZipFile(archive, 'w') as sink:
                for name in ('script/c10000.lua', 'script/c10000010.lua',
                             'script/c10019086.lua'):
                    sink.writestr(name, source.read(name))
            result = cov.run(tmp / 'out', zip_path=archive, heartbeat=0)
        self.assertEqual(result['scripts'], 3)
        self.assertEqual(result['missing_lines_total'], 0)
        self.assertEqual(result['placeholders'], {})

    def test_statement_lines_include_top_level_and_function_headers(self):
        lines = cov.statement_lines(SOURCE)
        self.assertIn(1, lines)     # local s,id=GetID()
        self.assertIn(2, lines)     # 文件级赋值
        self.assertIn(3, lines)     # 函数头
        self.assertIn(4, lines)     # if


if __name__ == '__main__':
    unittest.main()
