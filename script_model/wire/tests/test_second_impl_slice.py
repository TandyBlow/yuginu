# -*- coding: utf-8 -*-
"""独立第二实现：负控制与包独立性测试。

负控制必须真抓到预设错误（漏译/错参/增译/比较端不报），包独立性必须静态证明
独立包没有引用生产模块。
"""
import ast
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import slice_sites  # noqa: E402
from slice_stage import negatives_stage  # noqa: E402

PACKAGE = DOCS / 'second_impl'
ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')


def _lua(path):
    import zipfile
    with zipfile.ZipFile(str(ZIP)) as archive:
        return archive.read(path).decode('utf-8')


class NegativeControlTests(unittest.TestCase):
    def setUp(self):
        self.src = _lua('script/c10426067.lua')
        self.site = next(s for s in slice_sites.sites_of(self.src)
                         if s['shape'] == 'call_of_call')

    def test_dropped_site_is_detected(self):
        result = negatives_stage.case_drop(self.site, self.src)
        self.assertTrue(result['detected'], result)
        self.assertEqual(result['expected'], 'independent_view_loses_site')

    def test_swapped_arg_changes_signature(self):
        result = negatives_stage.case_swap(self.site, self.src)
        self.assertTrue(result['detected'], result)
        self.assertNotEqual(result['before']['signature'],
                            result['after']['signature'])

    def test_invented_site_is_detected(self):
        result = negatives_stage.case_invent(self.src)
        self.assertTrue(result['detected'], result)
        self.assertEqual(result['after']['dynamic_sites'],
                         result['before']['dynamic_sites'] + 1)

    def test_comparator_flags_wrong_argument(self):
        result = negatives_stage.case_compare_flags(self.site, self.src)
        self.assertTrue(result['detected'], result)
        self.assertIn('signature_mismatch', result['observed'])


class PackageIndependenceTests(unittest.TestCase):
    FORBIDDEN = ('script_model', 'wire.', 'closure_', 'cli')
    ALLOWED_PREFIX = ('lua_', 'slice_', 'run_slice')

    def _imports(self, path):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ''
                if node.level:
                    base = '.' * node.level + base
                names.append(base)
                names.extend(f'{base}.{alias.name}' for alias in node.names
                             if base)
        return names

    def test_no_production_imports(self):
        offenders = []
        for path in sorted(PACKAGE.glob('*.py')):
            for name in self._imports(path):
                if any(name.startswith(bad) or bad in name.split('.')
                       for bad in self.FORBIDDEN) and                         not name.startswith(self.ALLOWED_PREFIX):
                    offenders.append((path.name, name))
        self.assertEqual(offenders, [])

    def test_only_stdlib_and_intra_package(self):
        allowed_prefixes = ('lua_', 'slice_', 'run_slice')
        stdlib = set(sys.stdlib_module_names)
        offenders = []
        for path in sorted(PACKAGE.glob('*.py')):
            for name in self._imports(path):
                if name.startswith('.'):
                    continue
                root = name.split('.')[0]
                if root in stdlib or root in allowed_prefixes:
                    continue
                offenders.append((path.name, name))
        self.assertEqual(offenders, [])



if __name__ == '__main__':
    unittest.main()
