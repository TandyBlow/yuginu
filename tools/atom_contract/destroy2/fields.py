"""Eight separate proof scopes for each locally anchored source/clause relation."""
from ..common import dumps
import json


def emit(binding, fact, effect, observations, constants, card, functions):
    target = fact.get('target_provenance', {})
    safe = fact['route'] == 'A' and binding['schedule'] == 'operation_call_path'
    common = {k: binding[k] for k in ['card_id', 'fact_id', 'source_effect_ref', 'text_groups',
                                     'binding_method', 'binding_scope']}
    rows = []
    keys = {tuple(k) for k in json.loads(binding['text_groups'])}
    atoms = [a for a in card['atoms'] if (a['row'], a['effect_id']) in keys and a['type'] in
             ['DESTROY', 'DESTROY_MASS', 'NEGATE_EFFECT_AND_DESTROY', 'NEGATE_ACTIVATION_AND_DESTROY', 'SELF_DESTRUCT_AS_CONSEQUENCE']]
    def row(field, value, status, limit):
        old = []
        for atom in atoms:
            fields = atom['fields']
            previous = ({k: fields[k] for k in ['quantity', 'quantity_lower_bound', 'quantity_upper_bound', 'quantity_estimate']}
                        if field == 'quantity' else fields.get(field))
            if field in ['effect_row', 'effect_ownership']:
                previous = {'row': atom['row'], 'effect_id': atom['effect_id']}
            old.append({'type': atom['type'], 'row': atom['row'], 'ordinal': atom['ordinal'], 'value': previous})
        rows.append({**common, 'field': field, 'lua_value': dumps(value), 'status': status,
                     'legacy_removal_atoms': dumps(old),
                     'legacy_field_status': 'old_removal_atom_present' if old else 'no_bound_legacy_removal_atom',
                     'limit': limit, 'whole_effect_equivalent': None})
    row('effect_ownership', {'callback_candidates': observations, 'source_registration': effect.get('register', [])},
        'registered_callback_family_observed' if any(e['registered_to'] for e in observations) else 'unresolved_causal_instantiation',
        'Native callback identity is not unique source-effect instance identity; template/grant/type and delayed registration still matter.')
    row('target_owner', {k: target.get(k) for k in ['owner_relative_to_player', 'player', 'population']},
        'source_selector_descriptor' if safe and target.get('owner_relative_to_player') not in [None, 'unresolved'] else 'unresolved',
        'Player is relative to native tp; conditional handler/controller changes require a separate proof.')
    row('quantity', {k: target.get(k) for k in ['quantity_min', 'quantity_max', 'population', 'post_filter']},
        'dynamic_population_not_scoring_estimate' if safe and target.get('population') == 'matching_group_dynamic' else
        'source_selection_bounds_only' if safe and target.get('quantity_max') is not None else 'unresolved',
        'Selector bounds are not successful destruction counts. Legacy quantity estimates are not rule cardinalities; loops remain dynamic.')
    row('scopes_groups', target, 'simple_monster_population_proved' if binding['binding_method'] ==
        'unique_unfiltered_monster_population' else 'symbolic_predicates_require_review',
        'Retain complete source predicates, exclusions and label context; do not flatten them into legacy scope equality.')
    properties = sorted({e['property'] for e in observations if e['registered_to']})
    flag = constants['EFFECT_FLAG_CARD_TARGET']
    # 注册时刻观察不到 target 回调内动态设置的 CARD_TARGET（解析期 SelectTarget 同理）。
    # 判据只取 Lua 侧：该 fact 所属效果的 target 回调体内出现 SetProperty(EFFECT_FLAG_CARD_TARGET)
    # 或 SelectTarget，而注册属性无该位 → 注册观察不完整，不得把 false 当答案。
    dynamic = _target_sets_flag_dynamically(effect, functions, constants)
    row('is_targeting', [{'property': p, 'CARD_TARGET': bool(p & flag)} for p in properties],
        'dynamic_property_unobserved' if dynamic and properties and not any(p & flag for p in properties)
        else 'initialized_callback_family_property_observed' if properties else 'unresolved',
        'Observed properties belong to this callback family; registration cannot see flags set inside the '
        'target callback, so dynamic_property_unobserved marks an unobserved dynamic flag, not resolved targeting.')
    row('effect_row', [{'runtime_ref': e['runtime_ref'], 'range': e['range']} for e in observations],
        'pendulum_range_observed' if observations and all(e['range'] == constants['LOCATION_PZONE'] for e in observations)
        else 'unresolved_row_mapping', 'PZONE target selection does not imply a pendulum effect row.')
    row('is_self', target.get('population'), 'handler_expression_proved' if safe and target.get('population') == 'self' else 'unresolved',
        'Handler refers to the bound runtime effect, including granted or generated handlers; it need not be the script card.')
    attrs = effect.get('attrs', {})
    row('event_frequency', {k: attrs.get(k) for k in ['SetCode', 'SetType', 'SetCountLimit', 'SetReset']},
        'source_setters_preserved_not_frequency_equivalence',
        'Code/type/count/reset are separate facts. Shared keys, trigger eligibility and optionality require distinct contracts.')
    return rows


def _calls(node):
    if isinstance(node, dict):
        # AST 两种调用形态：Invoke（method/callee+内联 args）与 Call（callee+args）
        if node.get('node') in ('Call', 'Invoke'):
            yield node
        for value in node.values():
            yield from _calls(value)
    elif isinstance(node, list):
        for value in node:
            yield from _calls(value)


def _call_name(call):
    if call.get('node') == 'Invoke':
        return call.get('method') or (call.get('callee') or {}).get('name')
    return (call.get('callee') or {}).get('name')


def _sets_card_target_flag(call, constants):
    if _call_name(call) != 'SetProperty':
        return False
    for arg in call.get('args', []):
        if arg.get('node') == 'ConstRef' and arg.get('name') == 'EFFECT_FLAG_CARD_TARGET':
            return True
        if arg.get('node') == 'Lit' and arg.get('value') == constants['EFFECT_FLAG_CARD_TARGET']:
            return True
    return False


def _target_sets_flag_dynamically(effect, functions, constants):
    """该 effect 的 target 回调体内动态 SetProperty(EFFECT_FLAG_CARD_TARGET)/SelectTarget。"""
    for entry in effect.get('attrs', {}).get('SetTarget', []):
        obj, name = entry.get('obj', {}).get('id'), entry.get('name')
        definition = functions.get(f'{obj}.{name}', ('', '', {}))[2] if obj and name else {}
        for call in _calls(definition.get('body', {})):
            if _sets_card_target_flag(call, constants) or _call_name(call) == 'SelectTarget':
                return True
    return False
