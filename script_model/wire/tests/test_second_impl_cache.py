# -*- coding: utf-8 -*-
"""source_cache 测试：复用、隔离、事实不变、以及**缓存不提供什么保证**。

四条性质必须被证明，而不是被约定：
1. 重复解析辅助构造/公共库时复用同一次解析（计数可证）；
2. 索引是固定输入快照：同一索引内 loader 变了也不会被察觉（这条也要测，
   否则代码与文档就是两张皮）；
3. 显式 `invalidate` 之后重新取文本并按新文本建键，结果随新文本改变；
4. 带缓存与不带缓存得到的效果事实逐字段相同（语义规则未被改动）。
"""
import pathlib
import sys
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[2] / 'docs/wire'
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from second_impl import slice_effects, source_cache  # noqa: E402

ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')


class CacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = zipfile.ZipFile(str(ZIP))

    @classmethod
    def loader(cls, path):
        return cls.archive.read(path).decode('utf-8')

    def test_repeated_library_lookup_parses_once(self):
        index = source_cache.SourceIndex(self.loader)
        for _ in range(3):
            index.resolve('script/c10000.lua', 'aux.NecroValleyFilter')
        for _ in range(3):
            index.resolve('script/c10000.lua', 'Auxiliary.RitualUltimateTarget')
        # 公共库每次运行最多解析一次，不随查询次数增长
        self.assertEqual(index.parsed_paths.get('script/utility.lua'), 1)
        self.assertEqual(index.parsed_paths.get('script/procedure.lua'), 1)
        self.assertGreater(index.counters['hit'], 0)

    def test_snapshot_does_not_observe_loader_change(self):
        """同一索引内换文本不会被察觉——这是快照语义，必须被测试而不是被假设。"""
        texts = {'script/c10000.lua': self.loader('script/c10000.lua')}
        index = source_cache.SourceIndex(lambda path: texts[path])
        before = index.text('script/c10000.lua')
        texts['script/c10000.lua'] = before.replace(
            'EFFECT_TYPE_SINGLE', 'EFFECT_TYPE_FIELD', 1)
        self.assertEqual(index.text('script/c10000.lua'), before)
        self.assertEqual(index.counters['text'], 1)

    def test_invalidate_refreshes_after_text_change(self):
        original = self.loader('script/c10000.lua')
        mutated = original.replace('EFFECT_TYPE_SINGLE', 'EFFECT_TYPE_FIELD', 1)
        texts = {'script/c10000.lua': original,
                 'script/utility.lua': self.loader('script/utility.lua'),
                 'script/procedure.lua': self.loader('script/procedure.lua')}
        index = source_cache.SourceIndex(lambda path: texts[path])
        before = slice_effects.effect_facts(texts['script/c10000.lua'],
                                            'script/c10000.lua',
                                            lambda p: texts[p], index)
        texts['script/c10000.lua'] = mutated  # 同一路径，文本变了
        index.invalidate('script/c10000.lua')  # 显式作废后才重新取文本
        after = slice_effects.effect_facts(mutated, 'script/c10000.lua',
                                           lambda p: texts[p], index)
        self.assertNotEqual([f['type_text'] for f in before],
                            [f['type_text'] for f in after])

    def test_facts_identical_with_and_without_cache(self):
        for path in ('script/c10000.lua', 'script/c12061457.lua',
                     'script/c86449372.lua'):
            src = self.loader(path)
            plain = slice_effects.effect_facts(src, path, self.loader)
            index = source_cache.SourceIndex(self.loader)
            cached = slice_effects.effect_facts(src, path, self.loader, index)
            self.assertEqual(plain, cached, path)

    def test_helper_created_effect_is_still_found_with_cache(self):
        path = 'script/c12061457.lua'
        src = self.loader(path)
        index = source_cache.SourceIndex(self.loader)
        facts = slice_effects.effect_facts(src, path, self.loader, index)
        origins = {f['effect_var']: f['origin'] for f in facts}
        self.assertEqual(origins.get('e0'), 'helper_created')
        self.assertEqual(origins.get('e1'), 'create')


if __name__ == '__main__':
    unittest.main()
