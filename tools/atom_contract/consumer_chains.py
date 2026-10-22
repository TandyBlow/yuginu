"""Resolve lexical helper paths, including package re-exports; no runtime-hit claims."""
import ast
import collections
import csv
import importlib.util
import json
from .common import csv_out, dumps, write_json
from .static_values import scope_nodes


def scan_chains(out):
    aliases, functions, locations = {}, {}, {}
    for p in sorted((out / 'inputs/scorer').rglob('*.py')):
        rel = p.relative_to(out / 'inputs/scorer')
        parts = list(rel.with_suffix('').parts)
        package_init = parts[-1] == '__init__'
        if package_init:
            parts.pop()
        module = '.'.join(parts)
        package = module if package_init else module.rpartition('.')[0]
        tree = ast.parse(p.read_text(encoding='utf-8-sig'))
        imported = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom):
                prefix = '.' * n.level + (n.module or '')
                try:
                    origin = importlib.util.resolve_name(prefix, package) if n.level else prefix
                except (ValueError, ImportError):
                    continue
                for item in n.names:
                    if item.name != '*':
                        imported[item.asname or item.name] = origin + '.' + item.name
            elif isinstance(n, ast.Import):
                for item in n.names:
                    imported[item.asname or item.name.split('.')[0]] = item.name if item.asname else item.name.split('.')[0]
        aliases.update({module + '.' + k: v for k, v in imported.items()})
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbol = module + '.' + n.name
                functions[symbol] = (n, imported, module)
                locations[p.relative_to(out / 'inputs').as_posix(), n.name] = symbol

    def resolve(symbol):
        seen = set()
        while symbol not in seen:
            seen.add(symbol)
            if symbol in functions:
                return symbol
            if symbol not in aliases:
                return None
            symbol = aliases[symbol]
        return None

    edges, reverse = [], collections.defaultdict(set)
    for symbol, (definition, imported, module) in sorted(functions.items()):
        for n in scope_nodes(definition):
            if not isinstance(n, ast.Call):
                continue
            expr = ast.unparse(n.func)
            head, dot, tail = expr.partition('.')
            candidate = imported[head] + (dot + tail if dot else '') if head in imported else module + '.' + expr
            resolved = resolve(candidate)
            if resolved:
                reverse[resolved].add(symbol)
                edges.append({'caller': symbol, 'callee': resolved, 'line': n.lineno,
                              'expression': expr, 'strength': 'lexical_candidate'})
    csv_out(out / 'resolved-call-edges.csv', edges, ['caller', 'callee', 'line', 'expression', 'strength'])
    chains, unresolved, limited = [], 0, 0
    with (out / 'code-refs.csv').open(encoding='utf-8', newline='') as f:
        refs = list(csv.DictReader(f))
    for ref in refs:
        if ref['role'] not in ['read', 'typed_helper_read']:
            continue
        symbol = locations.get((ref['path'], ref['function']))
        if not symbol:
            continue
        todo, seen, hits = [(symbol, [symbol])], set(), 0
        while todo and hits < 32:
            current, chain = todo.pop()
            if current in seen:
                continue
            seen.add(current)
            if current.startswith(('scoring.', 'synergy.')):
                chains.append({'read_ref': ref['ref_id'], 'field': ref['field'],
                               'types': ref['types'], 'consumer': current,
                               'call_chain': dumps(list(reversed(chain))),
                               'status': 'lexical_candidate_not_executed_hit'})
                hits += 1
                continue
            if len(chain) < 10:
                todo += [(caller, chain + [caller]) for caller in sorted(reverse[current]) if caller not in seen]
        unresolved += not hits
        limited += bool(todo)
    csv_out(out / 'consumer-chains.csv', chains,
            ['read_ref', 'field', 'types', 'consumer', 'call_chain', 'status'])
    result = {'resolved_lexical_edges': len(edges), 'consumer_chain_candidates': len(chains),
              'reads_without_resolved_scoring_chain': unresolved, 'truncated_searches': limited,
              'status': 'draft_lexical_evidence',
              'limitations': ['Dynamic dispatch, method receivers, shadowing and runtime reachability are not proven.',
                             'Chains stop at the first scoring/synergy function and at depth 10 or 32 hits.']}
    write_json(out / 'consumer-chain-summary.json', result)
    return result
