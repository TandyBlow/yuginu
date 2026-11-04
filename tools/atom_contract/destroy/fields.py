"""Per-candidate-pair field audit. Matching values do not establish effect identity."""
from ..common import dumps
from .targets import simple_mask, symbols, target_fact


def enum_name(value):
    return value.get('name') if isinstance(value, dict) else value


def audit_pairs(card, effects, facts, functions):
    rows = []
    atoms = [a for a in card['atoms'] if a['type'] in ['DESTROY', 'DESTROY_MASS',
             'NEGATE_EFFECT_AND_DESTROY', 'NEGATE_ACTIVATION_AND_DESTROY', 'SELF_DESTRUCT_AS_CONSEQUENCE']]
    by_ref = {e['effect_ref']: e for e in effects}
    for ni, fact in enumerate(facts):
        effect = by_ref.get(fact['effect_ref'])
        if not effect:
            continue
        target = target_fact(fact, effect, functions)
        fact['target_provenance'] = target
        flags = symbols(effect['attrs'].get('SetProperty', []))
        prop = effect['attrs'].get('SetProperty', [])
        range_symbols = symbols(effect['attrs'].get('SetRange', []))
        lua_row = 2 if range_symbols == ['LOCATION_PZONE'] else None
        for atom in atoms:
            fields = atom['fields']
            pair = f'{card["card_id"]}/t{atom["row"]}.{atom["ordinal"]}/l{ni}'
            common = {'pair_id': pair, 'card_id': card['card_id'], 'cohort': card['raw']['side'],
                      'text_type': atom['type'], 'text_row': atom['row'], 'text_effect_id': atom['effect_id'],
                      'text_ordinal': atom['ordinal'], 'lua_effect_ref': fact['effect_ref'],
                      'lua_source_ref': f'{fact["source_path"]}::{fact["function"]}:{fact["span"]}:{fact["json_path"]}',
                      'lua_slot': fact['slot'], 'route': fact['route'],
                      'binding_status': 'not_established', 'whole_effect_equivalent': None}
            def emit(field, old, new, status, note=''):
                if fact['route'] == 'B':
                    status = 'unresolved_helper_binding'
                    note += ' Helper argument binding/instantiation has not been evaluated.'
                rows.append({**common, 'field': field, 'text_value': dumps(old),
                             'lua_value': dumps(new), 'status': status, 'note': note})
            owner = target.get('owner_relative_to_player', 'unresolved')
            player = target.get('player', {})
            if target.get('population') != 'self' and player != {'node': 'Name', 'id': 'tp'}:
                owner = 'unresolved'
            text_owner = enum_name(fields['target_owner'])
            emit('target_owner', text_owner, owner, 'unresolved' if owner == 'unresolved' else
                 'candidate_value_match' if owner == text_owner else 'candidate_value_conflict',
                 'Owner is relative to engine tp; helper parameter binding is not inferred.')
            lo, hi = target.get('quantity_min'), target.get('quantity_max')
            if fact.get('control_context', {}).get('loops'):
                lo, hi = None, None
            qty = fields['quantity']
            old_quantity = {k: fields[k] for k in ['quantity', 'quantity_lower_bound', 'quantity_upper_bound', 'quantity_estimate']}
            emit('quantity', old_quantity, {'min': lo, 'max': hi, 'population': target.get('population')},
                 'candidate_value_match' if lo == hi == qty else 'candidate_value_conflict' if
                 lo is not None and hi is not None and not lo <= qty <= hi else 'unresolved',
                 'Legacy quantity may be a scoring estimate. No execution count is inferred; loops/filters remain conditional.')
            emit('scopes_groups', fields['scopes_groups'],
                 {k: target.get(k) for k in ['own_location', 'opponent_location', 'filter',
                                            'rank', 'post_filter', 'excluded_card', 'population']}, 'unresolved',
                 'Selector locations/filter preserved; nested predicate semantics are not collapsed into card-level equality.')
            lua_targeting = 'EFFECT_FLAG_CARD_TARGET' in flags if prop and simple_mask(prop[0]) else None
            emit('is_targeting', fields['is_targeting'], lua_targeting,
                 'unresolved' if lua_targeting is None else 'candidate_value_match' if
                 fields['is_targeting'] == lua_targeting else 'candidate_value_conflict',
                 'Legacy False may be an unfilled action slot; effect metadata must be checked separately. Setter control flow remains relevant.')
            emit('effect_row', atom['row'], lua_row, 'candidate_value_conflict' if lua_row and lua_row != atom['row']
                 else 'candidate_value_match' if lua_row else 'unresolved')
            emit('is_self', fields['is_self'], target.get('population') == 'self',
                 'candidate_value_match' if fields['is_self'] and target.get('population') == 'self' else 'unresolved',
                 'False is often the parser default; it is not treated as a proven exclusion of self.')
            emit('effect_ownership', {'row': atom['row'], 'effect_id': atom['effect_id']},
                 {'source_effect': fact['effect_ref'], 'creation_function': effect['owner'],
                  'register': effect['register'], 'clone_parent': effect['clone_parent_ref'],
                  'description': effect['attrs'].get('SetDescription', [])}, 'unresolved',
                 'SetDescription Stringid index and text effect number are not assumed identical.')
            metas = [a for a in card['atoms'] if a['row'] == atom['row'] and a['effect_id'] == atom['effect_id']
                     and a['type'] in ['FREQUENCY_RESTRICTION', 'MANDATORY'] or
                     a['row'] == atom['row'] and a['effect_id'] == atom['effect_id'] and a['type'].startswith('TRIGGER_')]
            emit('event_frequency', [{'type': a['type'], 'payload': a['fields']['declaration_payload']} for a in metas],
                 {'SetCode': effect['attrs'].get('SetCode', []), 'SetType': effect['attrs'].get('SetType', []),
                  'SetCountLimit': effect['attrs'].get('SetCountLimit', [])}, 'unresolved',
                 'Event, optionality, reset and shared count keys require separate proofs.')
    return rows


def unpaired_fields(card, effects, facts):
    """An unavailable pair is visible for every field; it is never a zero/equality."""
    rows = []
    atoms = [a for a in card['atoms'] if a['type'] in ['DESTROY', 'DESTROY_MASS',
             'NEGATE_EFFECT_AND_DESTROY', 'NEGATE_ACTIVATION_AND_DESTROY', 'SELF_DESTRUCT_AS_CONSEQUENCE']]
    for field in ['target_owner', 'quantity', 'scopes_groups', 'is_targeting', 'effect_row',
                  'is_self', 'effect_ownership', 'event_frequency']:
        old = [{'type': a['type'], 'row': a['row'], 'effect_id': a['effect_id'],
                'value': a['fields'].get(field)} for a in atoms]
        rows.append({'pair_id': f'{card["card_id"]}/unpaired', 'card_id': card['card_id'],
                     'cohort': card['raw']['side'], 'text_type': '', 'text_row': '',
                     'text_effect_id': '', 'text_ordinal': '', 'lua_effect_ref': '',
                     'lua_source_ref': f'card-evidence.jsonl.gz#card_id={card["card_id"]}',
                     'lua_slot': '', 'route': '', 'binding_status': 'not_established',
                     'whole_effect_equivalent': None, 'field': field, 'text_value': dumps(old),
                     'lua_value': dumps({'effects': len(effects), 'source_paths': len(facts),
                                         'available': card['script'] is not None}),
                     'status': 'unavailable_script_input' if card['script'] is None else 'unresolved_no_effect_pair',
                     'note': 'No safe text/effect pairing established; inspect source facts and codes in card evidence.'})
    return rows
