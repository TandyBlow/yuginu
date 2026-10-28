# -*- coding: utf-8 -*-
"""closure_base — R_base 账面：v8 原子引用 / 豁免前提核验。"""
import hashlib
import json

from . import closure_fidelity

EXEMPTION_CLASS = {'EX-TEXT-ONLY': 'text_only',
                   'EX-IDENT-PROVEN': 'helper_call'}
_atoms = None
_sha_cache = {}


def atom_index():
    """(path, site) → v8 atom（身份字段供 base_verified 引用）。"""
    global _atoms
    if _atoms is None:
        from .closure_actions import ATOMS
        _atoms = {}
        with open(ATOMS, encoding='utf-8') as stream:
            for line in stream:
                atom = json.loads(line)
                _atoms.setdefault((atom['path'], atom['site']), atom)
    return _atoms


def zip_sha(path):
    """冻结 zip 内脚本正文 SHA（与总账 source_sha256 同口径）。"""
    if path not in _sha_cache:
        src = closure_fidelity.read_zip_lua(path)
        _sha_cache[path] = hashlib.sha256(src.encode('utf-8')).hexdigest()
    return _sha_cache[path]


def base_row(item, rules, atoms):
    """单条 base 核验：豁免前提 / v8 原子引用身份。"""
    row = item['row']
    kind = 'atom_ref' if row.get('existing_evidence') == 'atom_ref'         else 'exemption'
    out = {'id': item['id'], 'kind': kind, 'basis_id': None,
           'ledger_basis': None, 'atom': None, 'verdict': 'fail'}
    if kind == 'exemption':
        out['basis_id'] = row.get('basis_id')
        out['ledger_basis'] = row.get('ledger_basis')
        declared = rules.exemptions.get(out['basis_id'] or '')
        shaped = EXEMPTION_CLASS.get(out['basis_id']) == row.get('class')
        if declared and shaped and row.get('status') == 'not_applicable':
            out['verdict'] = 'pass'
        return out
    atom = atoms.get((row['path'], item['id'].split('#')[1]))
    if atom and atom['script_sha256'] == zip_sha(row['path']):
        out['atom'] = {'path': atom['path'], 'function': atom['function'],
                       'script_sha256': atom['script_sha256']}
        out['verdict'] = 'pass'
    return out


def base_placeholder(item):
    """折叠异常时的 base 账面（不查原子，仅照录总账声明）。"""
    row = item['row']
    kind = 'atom_ref' if row.get('existing_evidence') == 'atom_ref' \
        else 'exemption'
    return {'id': item['id'], 'kind': kind,
            'basis_id': row.get('basis_id') if kind == 'exemption' else None,
            'ledger_basis': row.get('ledger_basis') if kind == 'exemption'
            else None, 'atom': None, 'verdict': 'fail'}
