# -*- coding: utf-8 -*-
"""Q-7 验收影响：仅 Q-7 原因的 blocked 卡按待裁定重分类。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import acceptance_q7_impact as impact  # noqa: E402

Q7 = {'code': 'instance_no_record',
      'reasons': {'effect_key_without_records': 1}}
OTHER = {'code': 'differs'}


def record(verdict, blocked, unverified=None):
    return {'path': 'script/a.lua', 'verdict': verdict, 'blocked': blocked,
            'unverified': unverified or [], 'pending_rulings': []}


class ImpactTests(unittest.TestCase):

    def test_alternative(self):
        rows = [record('blocked', [Q7], [{'code': 'receiver_grounded_only'}]),
                record('blocked', [Q7]),
                record('blocked', [OTHER]),
                record('accepted_clean', [])]
        with tempfile.TemporaryDirectory() as root:
            path = pathlib.Path(root) / 'scripts.jsonl'
            path.write_text('\n'.join(json.dumps(row) for row in rows) + '\n',
                            encoding='utf-8')
            data = impact.run(path, pathlib.Path(root) / 'o')
        self.assertEqual(data['totals']['blocked'], 3)
        self.assertEqual(data['totals']['q7_blocked'], 2)
        self.assertEqual(data['totals']['other_blocked'], 1)
        self.assertEqual(data['alternative_verdicts'],
                         {'accepted_clean': 1, 'accepted_unverified': 1})


if __name__ == '__main__':
    unittest.main()
