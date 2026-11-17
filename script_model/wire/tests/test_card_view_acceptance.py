# -*- coding: utf-8 -*-
"""查看件的第 9 节：逐脚本验收判定（数据来自 slice_stage.acceptance 的产物）。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import script_verification as sv  # noqa: E402


def accept_row(path, verdict, blocked=(), unverified=(), pending=()):
    return {'path': path, 'verdict': verdict, 'records': 10, 'agrees': 8,
            'unjudged': 2, 'blocked': list(blocked),
            'unverified': list(unverified), 'pending_rulings': list(pending)}


class AcceptanceSectionTests(unittest.TestCase):

    def _dir(self, rows):
        tmp = tempfile.mkdtemp()
        target = pathlib.Path(tmp) / 'scripts.jsonl'
        target.write_text('\n'.join(json.dumps(row) for row in rows) + '\n',
                          encoding='utf-8')
        return tmp

    def test_blocked_verdict_renders_gap_and_unjudged(self):
        tmp = self._dir([accept_row(
            'script/a.lua', 'blocked',
            blocked=[{'code': 'instance_no_record', 'count': 1,
                      'reasons': {'effect_key_without_records': 1}}],
            unverified=[{'code': 'receiver_grounded_only', 'count': 2,
                         'note': '接收者只有绑定依据'}]),
            accept_row('script/b.lua', 'accepted_clean')])
        lines = sv.acceptance_section('script/a.lua', tmp)
        text = '\n'.join(lines)
        self.assertIn('未通过（有矛盾或缺记录）', text)
        self.assertIn('instance_no_record', text)
        self.assertIn('receiver_grounded_only', text)

    def test_clean_verdict(self):
        tmp = self._dir([accept_row('script/a.lua', 'accepted_clean')])
        text = '\n'.join(sv.acceptance_section('script/a.lua', tmp))
        self.assertIn('通过（按现行口径', text)

    def test_unverified_is_not_called_passed(self):
        tmp = self._dir([accept_row(
            'script/a.lua', 'accepted_unverified',
            unverified=[{'code': 'endpoint_not_in_contract', 'count': 3,
                         'note': '终点不在冻结合同里'}])])
        text = '\n'.join(sv.acceptance_section('script/a.lua', tmp))
        self.assertIn('未通过（无矛盾，但有字段核验不了）', text)
        self.assertNotIn('通过（按现行口径', text)

    def test_missing_script_is_reported_not_faked(self):
        tmp = self._dir([accept_row('script/b.lua', 'accepted_clean')])
        text = '\n'.join(sv.acceptance_section('script/a.lua', tmp))
        self.assertIn('无法给出判定', text)


if __name__ == '__main__':
    unittest.main()
