"""AST evidence inventory. Candidate references are never reported as executed reads."""
import ast
import collections
import pathlib
import sys
from .common import csv_out, dumps, write_json
from .static_values import callee, local_bindings, scope_nodes, values


def scan_refs(out):
    sys.path.insert(0, str(out / 'inputs/scorer'))
    from model.card import AtomEffect, TriggerCondition
    import dataclasses
    fields = {f.name for f in dataclasses.fields(AtomEffect)}
    triggers = [t.name for t in TriggerCondition]
    meta_path = out / 'inputs/scorer/parser/text_parser/_metadata_atoms.py'
    semantic_tree = ast.parse((meta_path.parent / '_semantic_atoms.py').read_text(encoding='utf-8'))
    semantic_types = {n.elts[0].value for n in ast.walk(semantic_tree)
                      if isinstance(n, ast.Tuple) and n.elts and isinstance(n.elts[0], ast.Constant)
                      and isinstance(n.elts[0].value, str) and n.elts[0].value.isupper()}
    meta_tree = ast.parse(meta_path.read_text(encoding='utf-8'))
    factory_types = semantic_types | {n.args[0].value for n in ast.walk(meta_tree)
        if isinstance(n, ast.Call) and callee(n) == 'a' and n.args and isinstance(n.args[0], ast.Constant)
        and isinstance(n.args[0].value, str)}
    refs, types, calls = [], collections.defaultdict(set), []
    for path in sorted((out / 'inputs/scorer').rglob('*.py')):
        rel = path.relative_to(out / 'inputs').as_posix()
        source = path.read_text(encoding='utf-8-sig')
        tree = ast.parse(source, filename=rel)
        module_bindings = local_bindings(tree, triggers)
        is_producer = '/parser/' in rel
        is_consumer = any(s in rel for s in ['/scoring/', '/synergy/', '/probability_tables/', '/model/'])
        scope_list = [('<module>', tree)] + [(n.name, n) for n in ast.walk(tree)
                                              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for fn, scope in scope_list:
            bindings = {**module_bindings, **local_bindings(scope, triggers)}
            if path == meta_path:
                if fn in ['a', '_meta_atom']:
                    bindings['type_'] = factory_types
                elif fn == 'build_metadata_atoms':
                    bindings['_type'] = semantic_types
            nodes = list(scope_nodes(scope))
            for n in nodes:
                base = {'path': rel, 'function': fn, 'line': getattr(n, 'lineno', 0)}
                def add(role, field='', type_set=(), strength='candidate', expr=None):
                    refs.append({**base, 'role': role, 'field': field,
                                 'types': dumps(sorted(type_set)), 'strength': strength,
                                 'expression': ast.unparse(n if expr is None else expr)})
                if isinstance(n, ast.Call):
                    name = callee(n)
                    calls.append({**base, 'callee': name, 'strength': 'lexical_call_not_runtime_proof'})
                    if is_producer and name == 'AtomEffect':
                        kw = {k.arg: k.value for k in n.keywords}
                        expr = kw.get('type', n.args[0] if n.args else None)
                        ts = values(expr, bindings, triggers)
                        meta = kw.get('is_meta')
                        kind = 'meta' if isinstance(meta, ast.Constant) and meta.value is True else 'action'
                        for t in ts:
                            types[t].add(kind)
                        add('constructor' if ts else 'dynamic_constructor', 'type', ts,
                            'finite_overapproximation' if ts else 'unresolved')
                        for field, value in kw.items():
                            add('constructor_value', field or '**kwargs', ts,
                                'explicit_assignment', value)
                    if is_producer and (name == '_meta_atom' or
                                        name == 'a' and rel.endswith('_metadata_atoms.py')):
                        expr = n.args[0] if n.args else None
                        ts = values(expr, bindings, triggers)
                        for t in ts:
                            types[t].add('meta')
                        add('meta_factory', 'declaration_payload', ts,
                            'finite_overapproximation' if ts else 'unresolved')
                    if is_consumer and name in ['getattr', 'hasattr', 'setattr'] and len(n.args) >= 2:
                        fs = values(n.args[1], bindings, triggers)
                        for field in fs & fields:
                            add('write' if name == 'setattr' else 'read', field,
                                strength='generic_attribute_candidate')
                    if is_consumer and (name in ['meta_value', 'find_atom', 'has_declaration',
                                                  'declaration_payload', 'declaration_names',
                                                  'declaration_first_name', 'declaration_pairs',
                                                  'declaration_atoms_by_type']):
                        ts = set().union(*(values(x, bindings, triggers) for x in n.args[1:]))
                        add('typed_helper_read', 'declaration_payload', ts,
                            'explicit_type_argument' if ts else 'unresolved')
                    if is_consumer and name.endswith(('.startswith', '.endswith')):
                        prefixes = values(n.args[0], bindings, triggers) if n.args else set()
                        add('type_pattern', 'type', prefixes, strength='unverified_type_prefix_context')
                if isinstance(n, ast.Attribute) and n.attr in fields:
                    if is_consumer or is_producer and isinstance(n.ctx, ast.Store):
                        add('write' if isinstance(n.ctx, ast.Store) else 'read', n.attr,
                            strength='generic_attribute_candidate')
                if is_producer and isinstance(n, (ast.Assign, ast.AnnAssign)):
                    targets = n.targets if isinstance(n, ast.Assign) else [n.target]
                    for target in targets:
                        if isinstance(target, ast.Attribute) and target.attr in fields:
                            ts = values(n.value, bindings, triggers) if target.attr == 'type' else set()
                            if target.attr == 'type':
                                for t in ts:
                                    types[t].add('unknown')  # Mutation inherits kind; do not guess its receiver.
                            add('type_reassignment' if target.attr == 'type' else 'field_assignment',
                                target.attr, ts, 'explicit_assignment' if ts or target.attr != 'type' else 'unresolved')
                if is_producer and rel.endswith('_semantic_atoms.py') and isinstance(n, ast.Tuple) and n.elts:
                    ts = values(n.elts[0], bindings, triggers)
                    if ts and all(t.isupper() for t in ts):
                        for t in ts:
                            types[t].add('meta')
                        add('semantic_factory_tuple', 'declaration_payload', ts, 'finite_overapproximation')
                if is_consumer and isinstance(n, ast.Constant) and isinstance(n.value, str):
                    if n.value.isupper() and len(n.value) > 2:
                        add('literal_key_candidate', 'type', [n.value], 'unverified_literal_context')
    for ref in refs:
        if ref['role'] == 'type_pattern':
            prefixes = json_loads(ref['types'])
            match = str.endswith if '.endswith(' in ref['expression'] else str.startswith
            ref['types'] = dumps(sorted(t for t in types if any(match(t, p) for p in prefixes)))
    # Generic reads remain generic; they must not inflate per-type consumer counts.
    refs.sort(key=lambda r: (r['path'], r['line'], r['function'], r['role'], r['field'], r['types']))
    for i, ref in enumerate(refs, 1):
        ref['ref_id'] = f'R{i:06d}'
    csv_out(out / 'code-refs.csv', refs,
            ['ref_id', 'path', 'function', 'line', 'role', 'field', 'types', 'strength', 'expression'])
    calls.sort(key=lambda r: (r['path'], r['function'], r['line'], r['callee']))
    csv_out(out / 'call-sites.csv', calls, ['path', 'function', 'line', 'callee', 'strength'])
    write_json(out / 'code-types.json', {t: sorted(k) for t, k in sorted(types.items())})
    result = {'refs': len(refs), 'call_sites': len(calls), 'finite_types': len(types),
              'dynamic_producers': sum(r['role'] == 'dynamic_constructor' or
                                       r['role'] == 'type_reassignment' and r['strength'] == 'unresolved' or
                                       r['role'] == 'meta_factory' and r['strength'] == 'unresolved' for r in refs),
              'limitations': ['Flow-insensitive finite values are candidates, not reachable-path proofs.',
                             'Generic attribute reads cannot be assigned to every atom type.',
                             'Lexical call sites do not establish indirect helper call chains.',
                             'Unknown dynamic producer expressions remain unresolved.']}
    write_json(out / 'code-summary.json', result)
    return result


def json_loads(value):
    import json
    return json.loads(value)
