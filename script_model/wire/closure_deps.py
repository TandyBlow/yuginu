# -*- coding: utf-8 -*-
"""closure_deps — O-DEP 依赖闭合记录（原语合同查表+实参事实照录）。"""
import hashlib

from . import closure_fidelity, closure_v2

_PRIM_BY_METHOD = {}
_DOMAIN_SHA = {}


def script_sha(path):
    if path not in _DOMAIN_SHA:
        src = closure_fidelity.read_zip_lua(path)
        _DOMAIN_SHA[path] = hashlib.sha256(src.encode('utf-8')).hexdigest()
    return _DOMAIN_SHA[path]


def bind(rules):
    global _PRIM_BY_METHOD
    for section in ('engine_endpoints', 'lib_domain_functions',
                    'lib_refs_non_domain', 'lua_std_primitives'):
        from .closure_rules import method_of
        for entry in rules.primitives.get(section, []):
            _PRIM_BY_METHOD[method_of(entry['sig'])] = entry


def arg_facts(node):
    facts = []
    for i, arg in enumerate(node.get('args', []) or []):
        kind = arg.get('node')
        fact = {'slot': i, 'value_kind': 'expr', 'literal': None,
                'ptr': _ptr_of(node, i)}
        if kind == 'Lit':
            fact.update(value_kind='lit', literal=arg.get('value'))
        elif kind == 'ConstRef':
            fact.update(value_kind='const_ref', literal=arg.get('name'))
        elif kind == 'Name':
            fact.update(value_kind='name', literal=arg.get('id'))
        facts.append(fact)
    return facts


def _ptr_of(node, i):
    return f"{node.get('_ptr')}/args/{i}" if node.get('_ptr') else None


def build(row, rules, versions):
    node = closure_v2.try_node(row['path'], row['ptr'])
    if not isinstance(node, dict):
        return None
    method = (row.get('callee') or {}).get('method')
    entry = _PRIM_BY_METHOD.get(method)
    from .closure_rules import receiver_ok
    if entry is None or not receiver_ok(entry, row.get('callee')):
        return None
    refs = []
    if entry.get('domain'):
        target = {'ref_kind': 'function_domain', 'primitive_id': None,
                  'domain_id': entry['domain']}
        deps = [{'kind': 'function_domain', 'key': None,
                 'domain_ref': {'domain_id': entry['domain']},
                 'primitive_id': None}]
        refs = [{'path': 'script/utility.lua', 'artifact': 'closure',
                 'key': f'script/utility.lua#/functions/{entry["domain"]}',
                 'ptr': f'/functions/{entry["domain"]}',
                 'sha256': script_sha('script/utility.lua')}]
    else:
        target = {'ref_kind': 'primitive', 'primitive_id': entry['id'],
                  'domain_id': None}
        deps = []
    with_ptr = dict(node)
    with_ptr['_ptr'] = row['ptr']
    payload = {'target': target, 'args': arg_facts(with_ptr)}
    evidence = _ev(row)
    evidence['target_refs'] = refs
    for inst in row['translation']:
        if inst['obligation'] == 'O-DEP':
            return {'id': inst['id'], 'obligation': 'O-DEP',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'dep_record',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': evidence, 'deps': deps,
                    'contract_versions': versions}
    return None


def _ident(row):
    return {'path': row['path'], 'function': row.get('function'),
            'script_sha256': row['source_sha256']}


def _ev(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}
