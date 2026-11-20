"""Source-only call/reference graph; unresolved callbacks and aliases remain explicit."""
import collections
import json
from ..common import dumps, ro
from ..lua_evidence import name, walk
from .control_context import controls


def canonical(symbol):
    return 'Auxiliary.' + symbol[4:] if symbol.startswith('aux.') else symbol


def library_functions(base):
    conn = ro(base / 'inputs/script_model/_out/v2.sqlite3')
    result = {}
    for path, digest, payload in conn.execute("SELECT path,sha256,json FROM v2_script WHERE kind='lib'"):
        script = json.loads(payload)
        for fn, body in script['functions'].items():
            result[canonical(fn)] = (path, digest, body)
    conn.close()
    return result


def function_map(script, libraries):
    result = dict(libraries)
    for fn, body in script.get('functions', {}).items():
        result[canonical(fn)] = (script['source']['path'], script['source']['sha256'], body)
    return result


def references(body):
    """All statically named calls and callback values, with physical JSON paths."""
    result = []
    for jp, n, span, ancestors in walk(body):
        kind = n.get('node')
        if kind == 'Call':
            result.append((canonical(name(n.get('callee'))), jp, span, n, 'call'))
        elif kind == 'Invoke':
            result.append((name(n.get('obj')) + ':' + n['method'], jp, span, n, 'method'))
        elif kind == 'Field':
            symbol = canonical(name(n))
            if symbol.startswith(('Auxiliary.', 'c')) or symbol == 'Duel.Destroy':
                result.append((symbol, jp, span, n, 'reference'))
    direct = {(api, span) for api, jp, span, node, mode in result if mode == 'call'}
    return [r for r in result if r[4] != 'reference' or (r[0], r[2]) not in direct]


def resolve_effects(script):
    effects, result = script.get('effects', []), []
    create_owners = collections.defaultdict(set)
    for fn, body in script.get('functions', {}).items():
        for jp, n, span, ancestors in walk(body.get('body', {})):
            if n.get('node') in ['Call', 'Invoke']:
                api = name(n.get('callee')) if n['node'] == 'Call' else n.get('method')
                if api in ['Effect.CreateEffect', 'Effect.GlobalEffect', 'Clone']:
                    create_owners[span].add(fn)
    for i, effect in enumerate(effects):
        owners = create_owners[effect.get('span')]
        owner = next(iter(owners)) if len(owners) == 1 else ''
        attrs, unresolved = {}, []
        inherited = None
        if effect.get('origin') == 'clone':
            parent = name(effect.get('clone_of'))
            candidates = [e for e in result if e['node_id'] == parent and e['owner'] == owner and owner]
            if candidates:
                inherited = candidates[-1]['effect_ref']
                attrs.update(candidates[-1]['attrs'])
            else:
                unresolved.append('clone_parent_unresolved')
        history = collections.defaultdict(list)
        for action in effect.get('attrs', []):
            attrs[action['set']] = action.get('args', [])
            history[action['set']].append(action)
        slots = {}
        for setter, role in [('SetOperation', 'operation'), ('SetCost', 'cost'), ('SetTarget', 'target'),
                             ('SetCondition', 'condition'), ('SetValue', 'value')]:
            args = attrs.get(setter, [])
            if not args:
                continue
            value = args[0]
            symbol = canonical(name(value))
            if symbol:
                slots[role] = symbol
            elif value.get('node') == 'FuncLit':
                slots[role] = f'inline/{i}/{role}'
            elif role in ['operation', 'cost', 'target', 'condition']:
                unresolved.append(role + '_callback_dynamic')
        result.append({'effect_ref': f'$.effects[{i}]', 'node_id': effect.get('node_id'),
                       'span': effect.get('span'), 'owner': owner, 'attrs': attrs,
                       'setter_history': dict(history), 'slots': slots,
                       'origin': effect.get('origin'), 'clone_parent_ref': inherited,
                       'register': effect.get('register', []), 'unresolved': unresolved})
    return result


def discover(script, libraries, extra_effects=()):
    functions = function_map(script, libraries)
    effects = resolve_effects(script) + list(extra_effects)
    for effect in effects:
        for role, symbol in effect['slots'].items():
            if symbol.startswith('inline/'):
                setter = {'operation': 'SetOperation', 'cost': 'SetCost', 'target': 'SetTarget',
                          'condition': 'SetCondition', 'value': 'SetValue'}[role]
                value = effect['attrs'][setter][0]
                functions[symbol] = (effect.get('source_path', script['source']['path']),
                                     effect.get('source_sha256', script['source']['sha256']), value)
    facts, gaps = [], []
    for effect in effects:
        for role, root in sorted(effect['slots'].items()):
            todo, seen = [(root, [])], set()
            while todo:
                symbol, chain = todo.pop()
                if symbol in seen:
                    continue
                seen.add(symbol)
                if len(chain) > 12 or len(seen) > 300:
                    gaps.append({'effect_ref': effect['effect_ref'], 'slot': role, 'symbol': symbol,
                                 'reason': 'bounded_graph_limit'})
                    continue
                if symbol not in functions:
                    gaps.append({'effect_ref': effect['effect_ref'], 'slot': role, 'symbol': symbol,
                                 'reason': 'missing_function_definition'})
                    continue
                path, digest, definition = functions[symbol]
                route = chain + [{'path': path, 'function': symbol, 'sha256': digest}]
                for api, jp, span, node, mode in references(definition.get('body', {})):
                    destruction_reason = (mode == 'call' and api in ['Duel.SendtoGrave', 'Duel.Remove', 'Duel.SendtoHand']
                        and any(n.get('node') == 'ConstRef' and n.get('name') == 'REASON_DESTROY'
                                for _, n, _, _ in walk(node.get('args', []))))
                    if api == 'Duel.Destroy' or destruction_reason:
                        facts.append({'effect_ref': effect['effect_ref'], 'slot': role, 'root': root,
                            'api': api,
                            'source_path': path, 'function': symbol, 'json_path': jp,
                            'span': span, 'source_sha256': digest, 'mode': mode,
                            'args': node.get('args', []), 'call_chain': route,
                            'control_context': controls(definition.get('body', {}), jp),
                            'route': 'B' if len(route) > 1 or path != script['source']['path'] else 'A',
                            'registered': bool(effect['register']), 'effect_origin': effect['origin']})
                        facts[-1]['constructor_call_chain'] = effect.get('constructor_call_chain', [])
                        if effect.get('constructor_call_chain'):
                            facts[-1]['route'] = 'B'
                    elif api in functions:
                        hop = {**route[-1], 'edge_mode': mode, 'edge_span': span, 'edge_json_path': jp}
                        todo.append((api, route[:-1] + [hop]))
                    elif mode == 'call' and (not api or not api.startswith(
                            ('Duel.', 'Card.', 'Effect.', 'Group.', 'Debug.', 'math.', 'string.', 'table.', 'bit.', 'coroutine.'))
                            and api not in ['pairs', 'ipairs', 'next', 'type', 'tonumber', 'tostring', 'assert',
                                            'error', 'select', 'unpack', 'setmetatable', 'getmetatable', 'pcall']):
                        gaps.append({'effect_ref': effect['effect_ref'], 'slot': role,
                                     'function': symbol, 'source_path': path, 'span': span,
                                     'symbol': api, 'reason': 'dynamic_or_missing_helper'})
                    elif mode == 'method' and api.rsplit(':', 1)[-1] in ['CopyEffect', 'ReplaceEffect']:
                        gaps.append({'effect_ref': effect['effect_ref'], 'slot': role,
                                     'symbol': api, 'reason': 'runtime_effect_copy'})
    # A Call's Field callee was also visited as a reference. Keep one source call per route.
    call_keys = {(f['effect_ref'], f['slot'], f['source_path'], f['span'], f['function'], f['api'])
                 for f in facts if f['mode'] == 'call'}
    facts = [f for f in facts if f['mode'] == 'call' or
             (f['effect_ref'], f['slot'], f['source_path'], f['span'], f['function'], f['api']) not in call_keys]
    unique = {dumps(f): f for f in facts}
    return effects, list(unique.values()), gaps
