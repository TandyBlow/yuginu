# -*- coding: utf-8 -*-
"""双跑一致性比较器：同输入同代码两次产出必须逐字节相同。"""
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import verify_determinism as vd  # noqa: E402


class CompareTests(unittest.TestCase):

    def _dirs(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        left, right = tmp / 'a', tmp / 'b'
        left.mkdir()
        right.mkdir()
        return left, right

    def test_identical_files(self):
        left, right = self._dirs()
        for target in (left, right):
            (target / 'instances.jsonl').write_text('{"a":1}\n', encoding='utf-8')
        result = vd.compare(left, right, files=['instances.jsonl'])
        self.assertTrue(result['instances.jsonl']['identical'])

    def test_differing_files(self):
        left, right = self._dirs()
        (left / 'instances.jsonl').write_text('{"a":1}\n', encoding='utf-8')
        (right / 'instances.jsonl').write_text('{"a":2}\n', encoding='utf-8')
        result = vd.compare(left, right, files=['instances.jsonl'])
        self.assertFalse(result['instances.jsonl']['identical'])

    def test_missing_on_one_side_is_not_silently_equal(self):
        left, right = self._dirs()
        (left / 'scripts.jsonl').write_text('x\n', encoding='utf-8')
        result = vd.compare(left, right, files=['scripts.jsonl'])
        self.assertFalse(result['scripts.jsonl']['identical'])
        self.assertEqual(result['scripts.jsonl']['reason'],
                         'missing_on_one_side')

    def test_absent_on_both_sides_is_skipped(self):
        left, right = self._dirs()
        result = vd.compare(left, right, files=['scripts.jsonl'])
        self.assertEqual(result, {})


if __name__ == '__main__':
    unittest.main()
