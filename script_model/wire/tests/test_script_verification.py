# -*- coding: utf-8 -*-
"""逐脚本核验段：没有记录时如实说没有；有记录时给出受检/未判/缺口。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import full_pool_content as fpc  # noqa: E402
from slice_stage import script_verification as sv  # noqa: E402

SRC = '''function s.f(c,e,tp)
\tlocal e1=Effect.CreateEffect(c)
\te1:SetType(EFFECT_TYPE_SINGLE)
\te1:SetCode(EFFECT_UPDATE_ATTACK)
\te1:SetCondition(s.con)
end
'''


class SectionTests(unittest.TestCase):
    def test_missing_records_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = sv.section('script/x.lua', tmp, SRC)
        joined = '\n'.join(text)
        self.assertIn('## 8.', joined)
        self.assertIn('没有该脚本的记录文件', joined)

    def test_empty_records_show_source_gaps(self):
        view = fpc.load_view(SRC)
        lines = sv.verification_lines('script/x.lua', [], view, names={},
                                      returns={}, sources=lambda _p: None)
        joined = '\n'.join(lines)
        self.assertIn('未记录位点', joined)
        self.assertIn('O-IDENT', joined)
        self.assertIn('受检字段内一致：0 条', joined)

    def test_load_records_reads_delivery_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'records'
            root.mkdir()
            (root / 'x.lua.jsonl').write_text(
                json.dumps({'id': 'a', 'obligation': 'O-REPR-STRUCT'}) + '\n',
                encoding='utf-8', newline='\n')
            records = sv.load_records(tmp, 'script/x.lua')
        self.assertEqual(len(records), 1)


class CardViewIntegrationTests(unittest.TestCase):
    def test_section_is_wired_into_render(self):
        from script_model.wire import card_view_verification
        with tempfile.TemporaryDirectory() as tmp:
            lines = card_view_verification.section(
                'script/x.lua', tmp, 'function s.f() end')
        self.assertIn('## 8.', '\n'.join(lines))


if __name__ == '__main__':
    unittest.main()
