# -*- coding: utf-8 -*-
"""克隆位点交叉核对：真实卡上的假认领必须为 0。

用三张真实卡当夹具（都来自固定 `script.zip`）：

- `c10218411.lua`：`local sg=sg1:Clone()` 克隆的是 **Group**；
- `c16719140.lua`：`local mg=g:Clone()` 的 `g` 是**参数**（身份证不出）；
- `c10000010.lua`：`local e2=e1:Clone()`，`e1` 是 `Effect.CreateEffect` 的绑定（能证明）。

前三张里只有第三张可以有「声称 Effect」的认领。前两张上任何 `O-REG` 或
`recv_kind=Effect` 的认领都是假阳性。
"""
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import clone_claim_crosscheck as ccc  # noqa: E402

CASES = ('script/c10218411.lua', 'script/c16719140.lua',
         'script/c10000010.lua')


class CorpusCloneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = ccc.run('script_model/_out/pool_delivery_full3',
                             paths=CASES)

    def test_no_false_claims_on_these_cards(self):
        self.assertEqual(self.result['false_claims'], [])

    def test_every_clone_row_got_an_identity(self):
        self.assertEqual(self.result['line_not_matched'], [])

    def test_cells_cover_three_identities(self):
        # Group 克隆判成 not_effect，参数克隆判成 unproven，真克隆判成 proven
        keys = set(self.result['cells'])
        self.assertTrue(any(key.startswith('not_effect|') for key in keys))
        self.assertTrue(any(key.startswith('unproven|') for key in keys))
        self.assertTrue(any(key.startswith('proven|') for key in keys))


class RecordCheckTests(unittest.TestCase):
    """直接拿单卡核对：Group 克隆与参数克隆不得有 O-REG 认领。"""

    def _script(self, path):
        import zipfile
        with zipfile.ZipFile(ccc.ZIP) as archive:
            src = archive.read(path).decode('utf-8')
        ledger = ccc.clone_rows({path})[path]
        record_file = (pathlib.Path('script_model/_out/pool_delivery_full3') /
                       'records' / (path.split('/')[-1] + '.jsonl'))
        return ccc.check_script(path, src, ledger, record_file)

    def test_group_clone_row_has_no_effect_claim(self):
        rows = self._script('script/c10218411.lua')
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row['identity'], 'not_effect')
            self.assertFalse(row['effect_claim'])
            self.assertEqual([item for item in row['claimed']
                              if item['obligation'] == 'O-REG'], [])

    def test_parameter_clone_row_has_no_effect_claim(self):
        rows = self._script('script/c16719140.lua')
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row['identity'], 'unproven')
            self.assertFalse(row['effect_claim'])

    def test_proven_clone_row_makes_an_effect_claim(self):
        rows = self._script('script/c10000010.lua')
        proven = [row for row in rows if row['identity'] == 'proven']
        self.assertTrue(proven)
        self.assertTrue(all(row['effect_claim'] for row in proven))


if __name__ == '__main__':
    unittest.main()
