"""Source-call inventory, and DESTROY candidates. This is not a Lua atom extractor."""
import collections
import json
from .common import csv_out, dumps, gz_out, ro, write_json


def walk(value, path='$', span=None, ancestors=()):
    if isinstance(value, dict):
        span = value.get('span', span)
        yield path, value, span, ancestors
        for key, child in value.items():
            yield from walk(child, path + '.' + key, span, ancestors + (value.get('node', ''),))
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from walk(child, f'{path}[{i}]', span, ancestors)


def name(value):
    if not isinstance(value, dict):
        return ''
    kind = value.get('node')
    if kind == 'Name':
        return value['id']
    if kind == 'Field':
        return name(value['obj']) + '.' + value['name']
    if kind == 'FunctionRef':
        return value.get('ref', '')
    return ''


def inventory(out):
    conn = ro(out / 'inputs/script_model/_out/v2.sqlite3')
    totals, destroys, counts = collections.Counter(), [], collections.Counter()
    with gz_out(out / 'lua-calls.jsonl.gz') as target:
        for path, kind, digest, payload, error in conn.execute(
                'SELECT path,kind,sha256,json,error FROM v2_script ORDER BY path'):
            if error or not payload:
                totals['error_scripts'] += 1
                continue
            script = json.loads(payload)
            functions = dict(script.get('functions', {}))
            functions['<top>'] = {'body': script.get('top_body', {}), 'span': None}
            slots = collections.defaultdict(list)
            for effect in script.get('effects', []):
                for slot, ref in effect.get('handlers', {}).items():
                    if isinstance(ref, str) and ref.startswith('fn/'):
                        slots[ref[3:]].append({'effect': effect.get('node_id'), 'slot': slot,
                                              'origin': effect.get('origin'),
                                              'registered': bool(effect.get('register'))})
            edges = collections.defaultdict(set)
            source_calls = []
            for fn, definition in functions.items():
                for jp, node, span, ancestors in walk(definition.get('body', {})):
                    if node.get('node') not in ['Call', 'Invoke']:
                        continue
                    api = name(node.get('callee')) if node['node'] == 'Call' else name(node.get('obj')) + ':' + node['method']
                    if api in functions:
                        edges[fn].add(api)
                    record = {'path': path, 'sha256': digest, 'kind': kind,
                              'card_id': script.get('card_id'), 'function': fn,
                              'json_path': ('$.top_body' if fn == '<top>' else '$.functions[' + dumps(fn) + '].body') + jp[1:],
                              'span': span, 'api': api, 'args': node.get('args', []),
                              'conditional': any(x in ancestors for x in ['IfStep', 'Branch', 'WhileStep', 'ForStep']),
                              'status': 'source_call_only', 'execution_count': None}
                    source_calls.append(record)
            # Source bodies only: effects/op_info/derived views are never recounted.
            for record in source_calls:
                routes = []
                for root, owners in slots.items():
                    todo, seen = [(root, [root])], set()
                    while todo:
                        fn, chain = todo.pop()
                        if fn in seen:
                            continue
                        seen.add(fn)
                        if fn == record['function']:
                            routes += [{**owner, 'call_chain': chain,
                                        'route': 'A' if len(chain) == 1 else 'B'} for owner in owners]
                        todo += [(nxt, chain + [nxt]) for nxt in sorted(edges[fn]) if nxt not in seen]
                record['effect_routes'] = routes
                target.write(dumps(record) + '\n')
                totals['source_calls'] += 1
                counts[record['api']] += 1
                if record['api'] == 'Duel.Destroy':
                    destroys.append({'card_id': record['card_id'], 'path': path,
                                     'function': record['function'], 'json_path': record['json_path'],
                                     'span': record['span'], 'args': dumps(record['args']),
                                     'effect_routes': dumps(routes), 'conditional': record['conditional'],
                                     'grade': '', 'status': 'unresolved_semantic_fields',
                                     'reason': 'Source call is not proof of old DESTROY field equivalence.'})
            totals[kind + '_scripts'] += 1
    conn.close()
    destroys.sort(key=lambda r: (r['path'], r['function'], r['json_path']))
    csv_out(out / 'destroy-evidence.csv', destroys,
            ['card_id', 'path', 'function', 'json_path', 'span', 'args', 'effect_routes',
             'conditional', 'grade', 'status', 'reason'])
    csv_out(out / 'lua-api-counts.csv', [{'api': a, 'source_calls': n} for a, n in sorted(counts.items())],
            ['api', 'source_calls'])
    totals['destroy_source_calls'] = len(destroys)
    totals['destroy_direct_candidate_cards'] = len({r['card_id'] for r in destroys if r['card_id'] is not None})
    result = dict(totals)
    result['status'] = 'source_inventory_draft_not_semantic_reconciliation'
    result['limitations'] = ['Local call routes are candidates; reachability and aliases are unresolved.',
                            'Library, dynamic, closure and clone routes are not fully evaluated.',
                            'No absence of a call is used to assign grade C.',
                            'Only DESTROY is reconciled at raw API level; remaining types await its closure.']
    write_json(out / 'lua-summary.json', result)
    return result
