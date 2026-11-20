"""Bounded symbolic provenance of Destroy arguments; no execution or scoring values."""
from ..common import dumps
from ..lua_evidence import name, walk


def symbols(value):
    return sorted({n['name'] for jp, n, sp, anc in walk(value) if n.get('node') == 'ConstRef'})


def literal(value):
    return value.get('value') if isinstance(value, dict) and value.get('node') == 'Lit' else None


def simple_mask(value):
    if value.get('node') == 'ConstRef':
        return True
    if value.get('node') == 'Lit':
        return isinstance(value.get('value'), int)
    if value.get('node') == 'BinOp' and value.get('op') in ['+', '|']:
        return simple_mask(value['lhs']) and simple_mask(value['rhs'])
    return False


def binding(body, variable, before):
    candidates = {}
    for jp, n, sp, anc in walk(body):
        if n.get('node') not in ['LocalAssign', 'Assign'] or before and sp and sp > before:
            continue
        for i, target in enumerate(n.get('targets', [])):
            if name(target) != variable or i >= len(n.get('values', [])):
                continue
            v = n['values'][i]
            candidates[dumps(v)] = (v, jp, sp, anc)
    return list(candidates.values())


def describe(expr, definition, effect, functions, before, depth=0, seen=()):
    if not isinstance(expr, dict) or depth > 8:
        return {'status': 'unresolved', 'reason': 'provenance_limit'}
    kind = expr.get('node')
    if kind == 'Name':
        variable = name(expr)
        if variable in seen:
            return {'status': 'unresolved', 'reason': 'binding_cycle', 'variable': variable}
        candidates = binding(definition.get('body', {}), variable, before)
        if len(candidates) == 1:
            value, jp, span, anc = candidates[0]
            result = describe(value, definition, effect, functions, span, depth + 1, seen + (variable,))
            return {**result, 'binding': {'variable': variable, 'json_path': jp, 'span': span,
                                        'conditional': any(x in anc for x in ['Branch', 'IfStep'])}}
        return {'status': 'unresolved', 'reason': 'ambiguous_binding' if candidates else 'parameter_or_event_group',
                'variable': variable, 'candidate_assignments': len(candidates)}
    if kind == 'Call':
        api, args = name(expr.get('callee')), expr.get('args', [])
        if api in ['Duel.GetFirstTarget', 'Duel.GetTargetCards', 'Duel.GetChainInfo']:
            if api == 'Duel.GetChainInfo' and (len(args) < 2 or args[1] != {'node': 'ConstRef', 'name': 'CHAININFO_TARGET_CARDS'}):
                return {'status': 'unresolved', 'reason': 'non_target_chain_info', 'api': api}
            root = effect['slots'].get('target')
            if root not in functions:
                return {'status': 'unresolved', 'reason': 'target_callback_unresolved', 'api': api}
            selects = [n for jp, n, sp, anc in walk(functions[root][2].get('body', {}))
                       if n.get('node') == 'Call' and name(n.get('callee')) == 'Duel.SelectTarget']
            if len(selects) == 1:
                result = describe(selects[0], functions[root][2], effect, functions, None, depth + 1, seen)
                result.update(target_callback=root, target_retrieval=api)
                return result
            target_cards = [(n, sp) for jp, n, sp, anc in walk(functions[root][2].get('body', {}))
                            if n.get('node') == 'Call' and name(n.get('callee')) == 'Duel.SetTargetCard']
            if not selects and len(target_cards) == 1 and len(target_cards[0][0].get('args', [])) == 1:
                node, span = target_cards[0]
                result = describe(node['args'][0], functions[root][2], effect, functions, span, depth + 1, seen)
                result.update(target_callback=root, target_retrieval=api, target_registration='Duel.SetTargetCard')
                return result
            return {'status': 'unresolved', 'reason': 'multiple_or_indirect_target_selectors', 'api': api,
                    'selector_count': len(selects)}
        layout = {'Duel.SelectTarget': (2, 3, 4, 5, 6, 1),
                  'Duel.SelectMatchingCard': (2, 3, 4, 5, 6, 1),
                  'Duel.GetMatchingGroup': (1, 2, 3, None, None, 0),
                  'Duel.GetFieldGroup': (0, 1, 2, None, None, None)}
        if api in layout:
            player, own, opp, lo, hi, filt = layout[api]
            if len(args) <= max(i for i in layout[api] if i is not None):
                return {'status': 'unresolved', 'reason': 'selector_argument_count', 'api': api}
            nonzero = lambda v: (isinstance(literal(v), int) and literal(v) > 0 or
                                 simple_mask(v) and bool(symbols(v)) and
                                 all(s.startswith('LOCATION_') for s in symbols(v)))
            owner = ('OWN' if literal(args[opp]) == 0 and nonzero(args[own]) else
                     'OPPONENT' if literal(args[own]) == 0 and nonzero(args[opp]) else
                     'BOTH' if nonzero(args[own]) and nonzero(args[opp]) else 'unresolved')
            return {'status': 'symbolic_selector', 'api': api, 'player': args[player],
                    'owner_relative_to_player': owner, 'own_location': args[own], 'opponent_location': args[opp],
                    'quantity_min': literal(args[lo]) if lo is not None else None,
                    'quantity_max': literal(args[hi]) if hi is not None else None,
                    'population': 'selected' if lo is not None else 'matching_group_dynamic',
                    'filter': args[filt] if filt is not None else None,
                    'excluded_card': args[7] if api in ['Duel.SelectTarget', 'Duel.SelectMatchingCard'] and len(args) > 7
                                     else args[4] if api == 'Duel.GetMatchingGroup' and len(args) > 4 else None}
        if api in ['Duel.GetAttacker', 'Duel.GetAttackTarget']:
            return {'status': 'symbolic_card', 'api': api, 'quantity_min': 1, 'quantity_max': 1,
                    'owner_relative_to_player': 'unresolved', 'population': 'battle_card'}
    if kind == 'Invoke':
        method, obj, args = expr['method'], expr['obj'], expr.get('args', [])
        if method == 'GetHandler' and name(obj) == (definition.get('params') or [''])[0]:
            return {'status': 'symbolic_self_card', 'quantity_min': 1, 'quantity_max': 1,
                    'owner_relative_to_player': 'OWN', 'population': 'self', 'receiver': obj}
        if method == 'GetOwner':
            return {'status': 'unresolved', 'reason': 'effect_owner_not_assumed_handler_or_controller',
                    'expression': expr}
        if method == 'Select' and len(args) >= 3:
            result = describe(obj, definition, effect, functions, before, depth + 1, seen)
            return {**result, 'selection_player': args[0], 'quantity_min': literal(args[1]),
                    'quantity_max': literal(args[2]), 'population': 'selected_from_group'}
        if method == 'Filter':
            result = describe(obj, definition, effect, functions, before, depth + 1, seen)
            return {**result, 'post_filter': args, 'quantity_min': 0,
                    'population': 'filtered_subset', 'pre_filter_quantity_min': result.get('quantity_min')}
        if method in ['GetMinGroup', 'GetMaxGroup']:
            result = describe(obj, definition, effect, functions, before, depth + 1, seen)
            return {**result, 'rank': {'operator': 'min' if method == 'GetMinGroup' else 'max', 'stat': args},
                    'quantity_min': None, 'quantity_max': None, 'population': 'stat_extremum_ties'}
        if method == 'GetFirst':
            result = describe(obj, definition, effect, functions, before, depth + 1, seen)
            return {**result, 'quantity_min': 1, 'quantity_max': 1, 'population': 'single_group_member',
                    'parent_status': result.get('status')}
    return {'status': 'unresolved', 'reason': 'unsupported_target_expression', 'expression': expr}


def target_fact(fact, effect, functions):
    if fact['mode'] != 'call' or not fact['args']:
        return {'status': 'unresolved', 'reason': 'callback_arguments_not_bound'}
    definition = functions.get(fact['function'], ('', '', {}))[2]
    result = describe(fact['args'][0], definition, effect, functions, fact['span'])
    reason = fact['args'][1] if len(fact['args']) > 1 else {}
    result.update(reason_symbols=symbols(reason), reason_static=simple_mask(reason),
                  reason_expression=reason)
    return result
