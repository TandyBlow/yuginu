# -*- coding: utf-8 -*-
"""translated 条目 ↔ v8 atoms：单键/双键、缺失、工件/形态错误。"""
import json
import pathlib
import sys
import tempfile
import unittest

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import ledger_translated_atoms as atoms_mod  # noqa: E402

FIELDS = {'path': 'p', 'site': '/s', 'function': 'f', 'script_sha256': 'x'}


def atom(atom_type):
    return dict(FIELDS, atom_type=atom_type)


A = atom('DESTROY')
B = atom('SEARCH')


def entry(key, artifact='v8_atoms', kind='atom'):
    rep = {'kind': kind, 'artifact': artifact, 'key': key}
    return {'id': 'p#/s#O-ACTION', 'obligation': 'O-ACTION',
            'status': 'translated', 'representation': rep}


def run(entries):
    with tempfile.TemporaryDirectory() as root:
        root = pathlib.Path(root)
        atoms = root / 'atoms.jsonl'
        with atoms.open('w', encoding='utf-8') as stream:
            for record in (A, B):
                stream.write(json.dumps(record) + '\n')
        ledger = root / 'ledger.jsonl'
        with ledger.open('w', encoding='utf-8') as stream:
            for item in entries:
                stream.write(json.dumps({'path': 'p', 'ptr': '/s',
                                         'translation': [item]}) + '\n')
        out = root / 'out'
        return atoms_mod.run(ledger, atoms, out)['totals']


class TranslatedAtomTests(unittest.TestCase):

    def test_single_and_multi_key(self):
        totals = run([entry([A]), entry([A, B])])
        self.assertEqual(totals['translated_proven'], 2)
        self.assertEqual(totals['multi_key_entries'], 1)
        self.assertEqual(totals['atoms_unreferenced'], 0)

    def test_missing_atom(self):
        totals = run([entry([{'path': 'p', 'site': '/nope',
                              'function': 'f', 'script_sha256': 'x',
                              'atom_type': 'DESTROY'}])])
        self.assertEqual(totals['C24_atom_missing'], 1)

    def test_wrong_artifact(self):
        self.assertEqual(run([entry([A], artifact='closure')])
                         ['C24_representation'], 1)

    def test_key_shape(self):
        self.assertEqual(run([entry([])])['C24_key_shape'], 1)


if __name__ == '__main__':
    unittest.main()
