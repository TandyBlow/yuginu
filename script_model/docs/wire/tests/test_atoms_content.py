# -*- coding: utf-8 -*-
"""v8 原子 API/位置核验：族规则方法、site、span、sha、lambda 例外。"""
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from slice_stage import atoms_content as atoms_mod  # noqa: E402

SRC = 'function f(c)\n Duel.Destroy(c,REASON_EFFECT)\nend\n'
LAMBDA = 'function f(c)\n local g=function()\n  Duel.Destroy(c,REASON_EFFECT)\n end\nend\n'
PATH = 'script/c1.lua'
SITE = '/functions/f/body/body/0/expr'
LAMBDA_SITE = '/functions/f/body/body/0/values/0/body/body/0/expr'


def build(root, src, site, span, methods=('Destroy',), sha=None):
    root = pathlib.Path(root)
    zip_path = root / 'scripts.zip'
    with zipfile.ZipFile(zip_path, 'w') as archive:
        archive.writestr(PATH, src)
        archive.writestr('script/constant.lua', '')
    digest = hashlib.sha256(src.encode()).hexdigest()
    coverage = root / 'coverage.json'
    coverage.write_text(json.dumps({'families': {'DESTROY': {
        'rules': ['Duel.%s(c,reason)' % methods[0]]}}}), encoding='utf-8')
    atoms = root / 'atoms.jsonl'
    atoms.write_text(json.dumps({
        'path': PATH, 'site': site, 'atom_type': 'DESTROY', 'span': span,
        'function': 'f', 'script_sha256': sha or digest}) + '\n',
        encoding='utf-8')
    return zip_path, atoms, coverage


def run(**kwargs):
    with tempfile.TemporaryDirectory() as root:
        z, a, c = build(root, **kwargs)
        out = pathlib.Path(root) / 'out'
        return atoms_mod.run(z, a, c, out)['totals']


class AtomTests(unittest.TestCase):

    def test_clean(self):
        totals = run(src=SRC, site=SITE, span=2)
        self.assertEqual(totals['atoms_proven'], 1, dict(totals))

    def test_wrong_api(self):
        totals = run(src=SRC, site=SITE, span=2, methods=('Remove',))
        self.assertEqual(totals['C26_api'], 1)

    def test_site_not_call(self):
        totals = run(src=SRC, site='/functions/f/body/body/0', span=2)
        self.assertEqual(totals['C26_site_not_call'], 1)

    def test_wrong_span(self):
        self.assertEqual(run(src=SRC, site=SITE, span=3)['C26_span'], 1)

    def test_wrong_sha(self):
        totals = run(src=SRC, site=SITE, span=2, sha='0' * 64)
        self.assertEqual(totals['C26_sha'], 1)

    def test_lambda_span_unjudged(self):
        totals = run(src=LAMBDA, site=LAMBDA_SITE, span=2)
        self.assertEqual(totals['span_unjudged'], 1)
        self.assertEqual(totals['atoms_proven'], 1)


if __name__ == '__main__':
    unittest.main()
