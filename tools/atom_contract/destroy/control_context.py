"""Retain symbolic branch/loop guards for source evidence, without solving them."""
from ..lua_evidence import walk


def controls(body, call_path):
    guards, loops = [], []
    for path, node, span, ancestors in walk(body):
        kind = node.get('node')
        if kind == 'IfStep':
            previous = []
            for i, branch in enumerate(node.get('branches', [])):
                prefix = path + f'.branches[{i}].body'
                if call_path.startswith(prefix):
                    guards += [{'condition': c, 'polarity': False, 'span': span} for c in previous]
                    guards.append({'condition': branch.get('cond'), 'polarity': True, 'span': span})
                previous.append(branch.get('cond'))
            if call_path.startswith(path + '.orelse'):
                guards += [{'condition': c, 'polarity': False, 'span': span} for c in previous]
        elif kind in ['WhileStep', 'RepeatStep', 'ForNumStep', 'ForInStep'] and call_path.startswith(path + '.body'):
            loops.append({'kind': kind, 'span': span, 'condition': node.get('cond'),
                          'start': node.get('start'), 'stop': node.get('stop')})
    return {'branch_guards': guards, 'loops': loops, 'early_return_semantics': 'not_solved'}
