"""Source gates including short circuit operands and preceding exits; no solver."""
from ..lua_evidence import walk, name
from ..destroy.control_context import controls


def context(body, call_path):
    result = controls(body, call_path)
    operands, exits = [], []
    for path, node, span, ancestors in walk(body):
        if node.get('node') == 'BinOp' and node.get('op') in ['and', 'or']:
            if call_path.startswith(path + '.rhs'):
                operands.append({'expression': node['lhs'], 'required_truth': node['op'] == 'and',
                                 'span': span, 'json_path': path + '.lhs'})
        for key, value in node.items():
            if key != 'body' or not isinstance(value, list):
                continue
            for index, stmt in enumerate(value):
                if call_path.startswith(path + f'.body[{index}]'):
                    for prior_index, prior in enumerate(value[:index]):
                        if any(n.get('node') in ['ReturnStep', 'Return'] for _, n, _, _ in walk(prior)):
                            exits.append({'json_path': path + f'.body[{prior_index}]',
                                          'statement': prior, 'status': 'path_condition_not_solved'})
    result.update(short_circuit_operands=operands, preceding_exit_candidates=exits)
    return result


def required_calls(expr):
    """Calls whose truth is required by a simple positive conjunction only."""
    if expr.get('node') == 'Call':
        return [(name(expr.get('callee')), expr.get('args', []))]
    if expr.get('node') == 'BinOp' and expr.get('op') == 'and':
        return required_calls(expr['lhs']) + required_calls(expr['rhs'])
    if expr.get('node') == 'Paren':
        return required_calls(expr['expr'])
    return []


def negation_guard(fact, definition):
    conditions = context(definition.get('body', {}), fact['json_path'])['branch_guards']
    for guard in conditions:
        if not guard['polarity'] or not guard.get('condition'):
            continue
        for api, args in required_calls(guard['condition']):
            if api in ['Duel.NegateEffect', 'Duel.NegateActivation'] and args == [{'node': 'Name', 'id': 'ev'}]:
                return api
    return None
