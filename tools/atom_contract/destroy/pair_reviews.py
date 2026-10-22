"""Reviewed field examples with explicit binding scope, never whole-card equality."""
from ..common import csv_out, dumps, read_lines


SPECS = [
    (5318639, 'target_owner', 'confirmed_legacy_field_domain_difference',
     'c5318639.target:21', {'relative_player': 'tp', 'eligible_controllers': 'BOTH'},
     'SelectTarget(tp,filter,tp,LOCATION_ONFIELD,LOCATION_ONFIELD,1,1,e:GetHandler()); legacy action owner is OPPONENT.'),
    (5318639, 'is_targeting', 'legacy_slot_default_vs_Lua_rule_fact',
     'c5318639.initial_effect:9', True,
     'SetProperty(EFFECT_FLAG_CARD_TARGET); action slot is False. Effect-level TARGETS_HOW is retained separately; no claim that every consumer reads the wrong slot.'),
    (5318639, 'scopes_groups', 'legacy_scope_does_not_encode_Lua_filter',
     'c5318639.filter:15', {'filter': 'Card.IsType(TYPE_SPELL+TYPE_TRAP)', 'locations': 'both ONFIELD'},
     'Legacy scope is CHAIN_REFERENCE=TRIGGERING_EFFECT, while Lua has EVENT_FREE_CHAIN and the spell/trap target filter.'),
    (43898403, 'quantity', 'selection_bounds_missing_from_legacy_action_fields',
     'c43898403.target:26|c43898403.activate:30', {'selection_min': 1, 'selection_max': 2,
                                               'resolution': 'related subset, at most two'},
     'Legacy quantity=1 and all bound/estimate slots=0. Do not turn the Lua maximum into an expected scoring value.'),
    (43898403, 'target_owner', 'confirmed_legacy_field_domain_difference',
     'c43898403.target:26', {'eligible_controllers': 'BOTH'},
     'Selector searches both LOCATION_ONFIELD ranges; legacy action owner is OPPONENT.'),
    (43898403, 'is_targeting', 'legacy_slot_default_vs_Lua_rule_fact',
     'c43898403.initial_effect:7', True, 'EFFECT_FLAG_CARD_TARGET is explicit; legacy action is_targeting=False.'),
    (4206964, 'effect_ownership', 'confirmed_one_text_group_to_two_cloned_Lua_effects',
     'c4206964.initial_effect', {'effects': ['$.effects[0]', '$.effects[1]'],
                               'events': ['EVENT_SUMMON_SUCCESS', 'EVENT_FLIP_SUMMON_SUCCESS'],
                               'shared_operation': 'c4206964.activate'},
     'One text effect lists normal/flip summon; clone inherits target/operation. One physical Destroy call is not counted as two source calls or unconditional executions.'),
    (4206964, 'is_targeting', 'legacy_slot_default_vs_Lua_rule_fact',
     'c4206964.initial_effect', True, 'Explicit CARD_TARGET property is inherited by the clone; legacy action slot remains False.'),
    (66788016, 'scopes_groups', 'legacy_scope_missing_selector_rank',
     'c66788016.activate:24', {'rank': 'min(Card.GetAttack)', 'eligible': 'faceup opponent MZONE'},
     'Legacy scope only records CARD_TYPE=MONSTER. Two conditional Destroy sites handle ties and the singleton; they are not summed as execution count.'),
    (97169186, 'scopes_groups', 'legacy_scope_missing_selector_rank',
     'c97169186.activate:24', {'rank': 'max(Card.GetDefense)', 'eligible': 'faceup opponent MZONE'},
     'Legacy scope only records CARD_TYPE=MONSTER; source selects maximal DEF and chooses one card on ties.'),
    (56120475, 'effect_ownership', 'confirmed_target_registered_from_attacker',
     'c56120475.target:18|:21|c56120475.activate:25|:27', {'target_registration': 'Duel.SetTargetCard(Duel.GetAttacker())'},
     'Target comes from the attacker and is retrieved with GetFirstTarget; no SelectTarget call is necessary. Event/condition/relatedness guards remain part of the rule.'),
    (56120475, 'is_targeting', 'legacy_slot_default_vs_Lua_rule_fact',
     'c56120475.initial_effect:6', True, 'Explicit CARD_TARGET flag; legacy action default False is a distinct slot from effect metadata.'),
    (12580477, 'quantity', 'legacy_mass_scoring_estimate_is_not_Lua_cardinality',
     'c12580477.activate:18|:19', {'population': 'all matching opponent MZONE cards', 'cardinality': 'dynamic'},
     'Text uses DESTROY_MASS with quantity=3; Lua GetMatchingGroup has no fixed rule count of three. Keep weighting in scoring.'),
]


def emit(out):
    cards = {r['card_id']: r for r in read_lines(out / 'cards.jsonl.gz') if r['card_id'] in {s[0] for s in SPECS}}
    rows = []
    for cid, field, status, source, value, note in SPECS:
        card = cards[cid]
        atoms = [a for a in card['atoms'] if a['type'] in ['DESTROY', 'DESTROY_MASS']]
        assert len(atoms) == 1
        atom = atoms[0]
        old = atom['fields'].get(field)
        if field == 'quantity':
            old = {k: atom['fields'][k] for k in ['quantity', 'quantity_lower_bound', 'quantity_upper_bound', 'quantity_estimate']}
        if field == 'effect_ownership':
            old = {'row': atom['row'], 'effect_id': atom['effect_id']}
        metas = [a for a in card['atoms'] if a['row'] == atom['row'] and a['effect_id'] == atom['effect_id'] and a['type'] == 'TARGETS_HOW']
        rows.append({'card_id': cid, 'card_name': card['raw']['card_name'], 'raw_cohort': card['raw']['side'],
                     'field': field, 'text_value': dumps(old), 'lua_rule_fact': dumps(value),
                     'source_ref': f'script/c{cid}.lua::{source}', 'status': status, 'fact_grade': 'A',
                     'binding_scope': 'reviewed card-specific correspondence for this field',
                     'effect_metadata_TARGETS_HOW': dumps([a['fields']['declaration_payload'] for a in metas]),
                     'whole_effect_equivalent': None, 'note': note})
    csv_out(out / 'pair-reviews.csv', rows, list(rows[0]))
    return {'reviewed_cards': len(cards), 'reviewed_field_rows': len(rows),
            'scope': 'selected fields only; remaining 1979-card binding/field obligations stay open'}
