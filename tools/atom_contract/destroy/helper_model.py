"""Index unambiguous helper-local CreateEffect/Set*/Register source statements.

Library V2 effects tables are empty. These audit records are not instantiated effects.
Reused receiver names and nested closures are excluded rather than guessed.
"""
import collections
from ..lua_evidence import name, walk


def helper_source_records(script):
    records = []
    for fn, definition in script.get('functions', {}).items():
        nodes = [(jp, n, sp) for jp, n, sp, anc in walk(definition.get('body', {})) if 'FuncLit' not in anc]
        creates = collections.defaultdict(list)
        for jp, n, span in nodes:
            if n.get('node') != 'LocalAssign':
                continue
            for target, value in zip(n.get('targets', []), n.get('values', [])):
                api = name(value.get('callee')) if value.get('node') == 'Call' else value.get('method')
                if api in ['Effect.CreateEffect', 'Effect.GlobalEffect', 'Clone']:
                    creates[name(target)].append((value, span, jp))
        local = {}
        for receiver, origins in creates.items():
            if len(origins) != 1:
                continue
            value, span, jp = origins[0]
            local[receiver] = {'node_id': receiver, 'span': span, 'creation': value,
                'origin': 'clone' if value.get('method') == 'Clone' else 'create',
                'clone_of': value.get('obj') if value.get('method') == 'Clone' else None,
                'attrs': [], 'register': [], 'audit_creation_json_path': jp}
        for jp, n, span in nodes:
            if n.get('node') != 'Invoke':
                continue
            receiver, method = name(n.get('obj')), n.get('method', '')
            if receiver in local and method.startswith('Set'):
                local[receiver]['attrs'].append({'set': method, 'args': n.get('args', []), 'span': span})
            if method == 'RegisterEffect' and n.get('args'):
                target = name(n['args'][0])
                if target in local:
                    local[target]['register'].append({'via': receiver + ':RegisterEffect',
                                                     'span': span, 'target': n.get('obj')})
        records += list(local.values())
    return records
