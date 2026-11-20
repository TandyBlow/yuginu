# -*- coding: utf-8 -*-
"""closure_actions — O-ACTION：wired=v8 原子引用；非 wired=动作原语引用。"""
import json
import pathlib

from . import closure_v2

ROOT = pathlib.Path(__file__).resolve().parents[2]
ATOMS = ROOT / 'script_model/docs/wire/export_v8/atoms.jsonl'
_atom_index = None

_PRIM_BY_METHOD = {}


def bind(rules):
    global _PRIM_BY_METHOD, _atom_index
    from .closure_rules import method_of
    for entry in rules.primitives.get('engine_endpoints', []):
        _PRIM_BY_METHOD[method_of(entry['sig'])] = entry
    if _atom_index is None:
        _atom_index = {}
        with open(ATOMS, encoding='utf-8') as f:
            for line in f:
                atom = json.loads(line)
                _atom_index.setdefault((atom['path'], atom['site']),
                                       []).append(atom)


def _ident(row):
    return {'path': row['path'], 'function': row.get('function'),
            'script_sha256': row['source_sha256']}


def _ev(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}


def build(row, versions):
    node_a = closure_v2.try_node(row['path'], row['ptr'])
    method = (row.get('callee') or {}).get('method')
    entry = _PRIM_BY_METHOD.get(method)
    from .closure_rules import receiver_ok
    if entry is None or not receiver_ok(entry, row.get('callee')):
        return None
    inst = next((i for i in row['translation']
                 if i['obligation'] == 'O-ACTION'), None)
    if inst is None:
        return None
    wired = entry.get('kind') == 'engine_action_wired'
    if wired:
        atoms = _atom_index.get((row['path'], row['ptr']), [])
        if not atoms:
            return None
        atom = atoms[0]
        reps = [{'kind': 'atom_ref', 'artifact': 'v8_atoms',
                 'identity': {'path': atom['path'], 'function':
                              atom['function'],
                              'script_sha256': atom['script_sha256']},
                 'payload': {'path': atom['path'], 'site': atom['site'],
                             'atom_type': atom['atom_type'],
                             'function': atom['function'],
                             'script_sha256': atom['script_sha256'],
                             'relation': atom.get('relation', 'action')}}]
    else:
        args = []
        for i, arg in enumerate(node_a.get('args', []) or []):
            kind = arg.get('node')
            args.append({'slot': i, 'value_kind':
                         'lit' if kind == 'Lit' else
                         'const_ref' if kind == 'ConstRef' else
                         'name' if kind == 'Name' else 'expr',
                         'literal': arg.get('value') if kind == 'Lit' else
                         arg.get('name') if kind == 'ConstRef' else
                         arg.get('id') if kind == 'Name' else None,
                         'ptr': f"{row['ptr']}/args/{i}"})
        reps = [{'kind': 'action_ref', 'artifact': 'closure',
                 'identity': _ident(row),
                 'payload': {'primitive_id': entry['id'], 'args': args,
                             'reason': None, 'effect_note':
                             entry.get('rw')}}]
    return {'id': inst['id'], 'obligation': 'O-ACTION',
            'claim': 'translated', 'basis_id': None,
            'representations': reps,
            'evidence': _ev(row), 'deps': [],
            'contract_versions': versions}
