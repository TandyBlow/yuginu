# -*- coding: utf-8 -*-
"""O-FIDELITY 记录独立复核：正例一致，改载荷即差异。"""
import copy
import hashlib
import pathlib
import sys
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import records_fidelity  # noqa: E402
from verify_closure_fidelity import _scan  # noqa: E402
from verify_closure_scan import read_zip_lua  # noqa: E402

PATH = 'script/c11125718.lua'


def build():
    src = read_zip_lua(PATH)
    sha = hashlib.sha256(src.encode('utf-8')).hexdigest()
    _names, _lua, _v2, want = _scan(PATH, src)
    record = {'id': f'{PATH}#/source#O-FIDELITY', 'obligation': 'O-FIDELITY',
              'evidence': {'source_ptr': '/source', 'source_sha256': sha},
              'representations': [{'kind': 'fidelity_report',
                                   'identity': {'script_sha256': sha},
                                   'payload': want}]}
    return record


class FidelityRecordTests(unittest.TestCase):

    def test_matching_record_agrees(self):
        row = records_fidelity.check_record(PATH, build())
        self.assertEqual(row['status'], 'agrees')

    def test_payload_mismatch_differs(self):
        record = build()
        record['representations'][0]['payload'] = copy.deepcopy(
            record['representations'][0]['payload'])
        record['representations'][0]['payload']['mismatches'] = 1
        self.assertEqual(records_fidelity.check_record(PATH, record)['status'],
                         'differs')

    def test_identity_sha_mismatch_differs(self):
        record = build()
        record['evidence']['source_sha256'] = '0' * 64
        self.assertEqual(records_fidelity.check_record(PATH, record)['status'],
                         'differs')


if __name__ == '__main__':
    unittest.main()
