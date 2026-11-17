# -*- coding: utf-8 -*-
"""deps/target_refs/版本审计：目标 id、键集、枚举、定位字段。"""
import collections
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import delivery_target_audit as audit  # noqa: E402

IDS = {'PC-X'}
DOMAINS = {'Auxiliary.X'}
VERSIONS = {'criteria': 'c', 'primitives': 'p', 'fields': 'f'}
SHA = 'a' * 64


def record(deps=None, refs=None, versions=None):
    return {'id': 'r',
            'contract_versions': versions or {
                'criteria': 'c', 'primitives': 'p', 'fields': 'f',
                'roster_sha256': SHA},
            'evidence': {'target_refs': refs or []},
            'deps': deps or []}


def run(rec):
    totals = collections.Counter()
    samples = []
    audit.check_record(rec, IDS, DOMAINS, VERSIONS, totals, samples)
    return totals


class TargetAuditTests(unittest.TestCase):

    def test_clean(self):
        totals = run(record(
            deps=[{'kind': 'primitive', 'primitive_id': 'PC-X'},
                  {'kind': 'function_domain',
                   'domain_ref': {'domain_id': 'Auxiliary.X'}},
                  {'kind': 'instance', 'key': 'k'}],
            refs=[{'path': 'script/c1.lua', 'artifact': 'closure',
                   'key': 'k', 'ptr': None, 'sha256': None}]))
        self.assertEqual(totals['deps'], 3)
        self.assertEqual(totals['target_refs'], 1)
        self.assertEqual(totals['fail_dep_primitive'], 0, dict(totals))
        self.assertEqual(totals['fail_ref_keys'], 0)

    def test_bad_targets(self):
        totals = run(record(deps=[{'kind': 'primitive',
                                   'primitive_id': 'PC-NO'},
                                  {'kind': 'function_domain',
                                   'domain_ref': {'domain_id': 'No.X'}},
                                  {'kind': 'other', 'key': 'k'},
                                  {'kind': 'instance', 'key': 'k',
                                   'primitive_id': 'PC-X'}]))
        self.assertEqual(totals['fail_dep_primitive'], 1)
        self.assertEqual(totals['fail_dep_domain'], 1)
        self.assertEqual(totals['fail_dep_kind'], 1)
        self.assertEqual(totals['fail_dep_locator'], 1)

    def test_bad_refs(self):
        totals = run(record(refs=[
            {'path': 'p', 'artifact': 'bad', 'key': 'k', 'ptr': None},
            {'path': 'p', 'artifact': 'closure', 'key': 'k', 'ptr': None,
             'sha256': 'x'}]))
        self.assertEqual(totals['fail_ref_keys'], 1)
        self.assertEqual(totals['fail_ref_artifact'], 1)
        self.assertEqual(totals['fail_ref_sha'], 1)

    def test_versions(self):
        totals = run(record(versions={'criteria': 'c', 'primitives': 'nope',
                                      'fields': 'f', 'roster_sha256': 'x'}))
        self.assertEqual(totals['fail_version'], 1)
        self.assertEqual(totals['fail_roster_sha'], 1)


if __name__ == '__main__':
    unittest.main()
