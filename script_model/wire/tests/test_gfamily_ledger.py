# -*- coding: utf-8 -*-
"""17 组起始缺口账本：分母不许被改小，覆盖按逐实例位点算。

账本（`backlog.json`）是冻结基线：17 项、合计 2,647,430 个开放实例。这里只做
「对账」——每组的起始位点数照抄，再看交付里该位点上有没有记录。任何测试失败都
说明有人动了分母或对账规则。
"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import gfamily_ledger as gl  # noqa: E402


def write_records(root, path, ids):
    target = pathlib.Path(root) / 'records'
    target.mkdir(parents=True, exist_ok=True)
    (target / (path.split('/')[-1] + '.jsonl')).write_text(
        '\n'.join(json.dumps({'id': record_id,
                              'obligation': record_id.rsplit('#', 1)[-1]})
                  for record_id in ids) + '\n', encoding='utf-8')


class LedgerArithmeticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backlog, cls.digest, _path = gl.load_backlog()

    def test_seventeen_groups_and_frozen_total(self):
        self.assertEqual(self.backlog['totals']['items'], 17)
        self.assertEqual(len(self.backlog['items']), 17)
        self.assertEqual(self.backlog['totals']['call_sites'], 2647430)
        self.assertEqual(sum(item['call_sites'] for item in
                             self.backlog['items']), 2647430)

    def test_every_gap_group_from_the_goal_is_present(self):
        goal = {'G-reg', 'G-dep', 'G-action', 'G-trigger', 'G-condition',
                'G-cost', 'G-target', 'G-limit', 'G-duration', 'G-structure',
                'G-identity', 'G-decl', 'G-helper', 'G-fidelity', 'G-oper',
                'G-dynamic', 'G-review'}
        self.assertEqual({item['id'] for item in self.backlog['items']}, goal)

    def test_backlog_digest_is_the_pinned_one(self):
        self.assertTrue(self.digest.startswith(gl.BACKLOG_SHA))

    def test_empty_delivery_covers_nothing_but_keeps_denominator(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = gl.build(pathlib.Path(tmp) / 'records')
        self.assertEqual(payload['totals']['baseline_open'], 2647430)
        self.assertEqual(payload['totals']['covered'], 0)
        self.assertEqual(payload['totals']['ledgered_ptrs'], 340)

    def test_one_record_covers_its_own_instance_only(self):
        item = next(item for item in self.backlog['items']
                    if item['id'] == 'G-condition')
        ptr = item['source_ptrs'][0]
        path = ptr.split('#', 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            write_records(tmp, path, [f'{ptr}#O-CONDITION'])
            payload = gl.build(pathlib.Path(tmp) / 'records')
        group = next(group for group in payload['groups']
                     if group['id'] == 'G-condition')
        self.assertEqual(group['covered'], 1)
        self.assertEqual(group['covered_by_other_obligation'], 0)
        self.assertEqual(group['no_record'], group['ledgered_ptrs'] - 1)

    def test_record_with_another_obligation_is_not_counted_as_covered(self):
        item = next(item for item in self.backlog['items']
                    if item['id'] == 'G-target')
        ptr = item['source_ptrs'][0]
        path = ptr.split('#', 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            write_records(tmp, path, [f'{ptr}#O-REPR-STRUCT'])
            payload = gl.build(pathlib.Path(tmp) / 'records')
        group = next(group for group in payload['groups']
                     if group['id'] == 'G-target')
        self.assertEqual(group['covered'], 0)
        self.assertEqual(group['covered_by_other_obligation'], 1)

    def test_dynamic_group_accepts_the_structure_atom(self):
        # 「动态值保留完整表达式」由结构原子承载，所以结构记录也算覆盖
        item = next(item for item in self.backlog['items']
                    if item['id'] == 'G-dynamic')
        ptr = item['source_ptrs'][0]
        path = ptr.split('#', 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            write_records(tmp, path, [f'{ptr}#O-REPR-STRUCT'])
            payload = gl.build(pathlib.Path(tmp) / 'records')
        group = next(group for group in payload['groups']
                     if group['id'] == 'G-dynamic')
        self.assertEqual(group['covered'], 1)


if __name__ == '__main__':
    unittest.main()
