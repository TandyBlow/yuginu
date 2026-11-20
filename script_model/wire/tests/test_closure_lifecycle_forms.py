# -*- coding: utf-8 -*-
"""Q-§7 B/C/D：库内生命周期、空装配、无直接注册、库效果 Clone。"""
import unittest

from .. import closure_lifecycle, closure_pool, closure_run


CASES = {
    'script/c10928224.lua': '/effects/0',   # 库内创建并注册
    'script/c19316241.lua': '/effects/6',   # 纯 Clone：无独立装配
    'script/c1295111.lua': '/effects/1',    # 模板：无直接注册
    'script/c58153103.lua': '/effects/2',   # Clone 自库返回效果
    'script/c89883517.lua': '/effects/2',   # 只有 SetLabel：装配为空
}


class LifecycleFormTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        rules, versions = closure_pool.setup()
        cls.payload = {}
        for path, rows in closure_pool._ledger_groups(set(CASES)):
            ptr = CASES.get(path)
            if ptr is None:
                continue
            index = {(row['path'], row['ptr']): row for row in rows}
            for row, inst in closure_pool._open_instances(rows):
                if inst['obligation'] != 'O-REG' or row['ptr'] != ptr:
                    continue
                for record in closure_run._dispatch(row, rules, index,
                                                    versions):
                    cls.payload[path] = record['representations'][0][
                        'payload']

    def test_library_owned_assembly_and_registration(self):
        payload = self.payload['script/c10928224.lua']
        self.assertEqual(payload['creation']['origin'], 'library_return')
        self.assertEqual(payload['runtime_context']['lib_owner'], 'e1')
        self.assertTrue(payload['assembly'])
        self.assertTrue(all(
            key.startswith('script/utility.lua#') for key in payload['assembly']))
        self.assertTrue(payload['registration']['call_ptr'].startswith(
            'script/utility.lua#'))
        self.assertTrue(payload['runtime_context']['grant_refs'])

    def test_clone_without_assembly_still_has_record(self):
        payload = self.payload['script/c19316241.lua']
        self.assertEqual(payload['creation']['origin'], 'local_create')
        self.assertEqual(payload['assembly'], [])
        self.assertIsNotNone(payload['registration'])

    def test_unregistered_template_is_recorded_as_absent(self):
        payload = self.payload['script/c1295111.lua']
        self.assertIsNone(payload['registration'])
        self.assertTrue(payload['assembly'])
        self.assertTrue(payload['runtime_context']['grant_refs'])

    def test_clone_of_library_effect_keeps_local_lifecycle(self):
        payload = self.payload['script/c58153103.lua']
        self.assertEqual(payload['creation']['origin'], 'library_return')
        self.assertTrue(payload['creation']['lib_creation_ptr'].startswith(
            'script/utility.lua#'))
        self.assertTrue(all(
            key.startswith('script/c58153103.lua#')
            for key in payload['assembly']))
        self.assertEqual(payload['runtime_context']['lib_owner'], None)
        self.assertFalse(payload['registration']['call_ptr'].startswith(
            'script/utility.lua#'))

    def test_label_only_effect_has_empty_assembly(self):
        payload = self.payload['script/c89883517.lua']
        self.assertEqual(payload['assembly'], [])
        self.assertIsNotNone(payload['registration'])
        self.assertTrue(payload['runtime_context']['grant_refs'])

    def test_unproven_creation_still_refused(self):
        rules, versions = closure_pool.setup()
        for path, rows in closure_pool._ledger_groups({'script/c1295111.lua'}):
            index = {(row['path'], row['ptr']): row for row in rows}
            row = dict(index[(path, '/effects/1')])
            row['source_candidates'] = [
                '/functions/c1295111.initial_effect/body/body/0']
            self.assertIsNone(
                closure_lifecycle.build(row, index, versions))
            break


if __name__ == '__main__':
    unittest.main()
