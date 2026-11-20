"""Catalog effects authored inside called same-version library helpers; no instantiation."""
import copy
import json
from ..common import ro
from .graph import canonical, function_map, references, resolve_effects
from .helper_model import helper_source_records


def library_effects(base):
    conn = ro(base / 'inputs/script_model/_out/v2.sqlite3')
    by_owner = {}
    for path, digest, payload in conn.execute("SELECT path,sha256,json FROM v2_script WHERE kind='lib'"):
        script = json.loads(payload)
        if not script.get('effects'):
            script['effects'] = helper_source_records(script)
        for effect in resolve_effects(script):
            effect.update(source_path=path, source_sha256=digest)
            by_owner.setdefault(canonical(effect['owner']), []).append(effect)
    conn.close()
    return by_owner


def generated_candidates(script, libraries, by_owner):
    functions = function_map(script, libraries)
    roots = [fn for fn in script['functions'] if fn.endswith('.initial_effect')]
    todo, seen, result = [(root, []) for root in roots], set(), []
    while todo:
        fn, chain = todo.pop()
        fn = canonical(fn)
        if fn in seen or fn not in functions or len(chain) > 8 or len(seen) > 200:
            continue
        seen.add(fn)
        path, digest, definition = functions[fn]
        route = chain + [{'path': path, 'function': fn, 'sha256': digest}]
        for source in by_owner.get(fn, []):
            effect = copy.deepcopy(source)
            effect['effect_ref'] = path + '::' + source['effect_ref']
            effect['constructor_call_chain'] = route
            effect['instantiation_status'] = 'helper_authored_effect_candidate_not_runtime_instantiated'
            for role, slot in list(effect['slots'].items()):
                if slot.startswith('inline/'):
                    effect['slots'][role] = 'inline/generated/' + path + '/' + slot
            result.append(effect)
        for api, jp, span, node, mode in references(definition.get('body', {})):
            if mode == 'call' and api in functions:
                hop = {**route[-1], 'edge_span': span, 'edge_json_path': jp,
                       'actual_arguments': node.get('args', [])}
                todo.append((api, route[:-1] + [hop]))
    return result
