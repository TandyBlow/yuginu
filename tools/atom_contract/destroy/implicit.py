"""Separate the two observed IMPLICIT_ZONE_OPERATION contracts without migrating code."""
import collections
from ..common import csv_out, dumps, read_lines, write_json


DECL = 'IMPLICIT_ZONE_OPERATION/DECLARATION_ZONE'
META = 'IMPLICIT_ZONE_OPERATION/EFFECT_OPPONENT_CHOICE'


def contract_id(atom):
    payload = atom['fields']['declaration_payload']
    if atom['row'] == 0 and atom['is_meta'] is False and set(payload) == {'zone', 'has_all'}:
        return DECL
    if atom['row'] == 1 and atom['is_meta'] is True and set(payload) == {'zones', 'is_mandatory'}:
        return META
    raise ValueError(f'Unknown same-name contract shape: {atom["card_id"]}/{atom["row"]}/{atom["ordinal"]}')


def contracts(base, out):
    instances, domains = [], collections.Counter()
    counts, cards = collections.Counter(), collections.defaultdict(set)
    for atom in read_lines(out / 'implicit-instances.jsonl.gz'):
        key = contract_id(atom)
        counts[key] += 1
        cards[key].add(atom['card_id'])
        payload = atom['fields']['declaration_payload']
        instances.append({'contract_id': key, 'card_id': atom['card_id'], 'row': atom['row'],
                          'effect_id': atom['effect_id'], 'ordinal': atom['ordinal'], 'is_meta': atom['is_meta'],
                          'base_value': atom['fields']['base_value'], 'payload_json': dumps(payload)})
        for field, value in payload.items():
            domains[key, field, dumps(value)] += 1
    rows = [
        {'contract_id': DECL, 'old_type': 'IMPLICIT_ZONE_OPERATION', 'kind': 'action', 'row': 0,
         'instances': counts[DECL], 'cards': len(cards[DECL]), 'payload_fields': 'zone|has_all',
         'definition': 'Card-level main-text zone keyword hint used to discount implicit activation conditions.',
         'producer_refs': 'scorer/parser/text_parser/_declaration.py:47|:285',
         'consumer_refs': 'scorer/scoring/acc/_isd_support.py:108|scorer/scoring/acc/_cond_main.py:74|scorer/scoring/acc/_isd_nm.py:28',
         'consumer_gates': 'ROW_MAIN containing ON_ACTIVATION_CONDITIONAL suppresses the hint; read is through declaration_payload(row0).',
         'action_view': 'Excluded by _METADATA_TYPES name filter despite is_meta=False; direct declaration reader still consumes it.',
         'missing_atom_default': '(None,False)',
         'lua_migration_requirement': 'Prove selector/activation precondition per effect; do not treat whole-card keyword co-occurrence as a rule.',
         'grade': '', 'status': 'text_contract_split_complete_lua_mapping_pending'},
        {'contract_id': META, 'old_type': 'IMPLICIT_ZONE_OPERATION', 'kind': 'meta', 'row': 1,
         'instances': counts[META], 'cards': len(cards[META]), 'payload_fields': 'zones|is_mandatory',
         'definition': 'Effect-level opponent-choice text hint; zones come from keywords and is_mandatory from 必须 in the first 50 characters.',
         'producer_refs': 'scorer/parser/text_parser/_semantic_atoms.py:33|:418|scorer/parser/text_parser/_metadata_atoms.py:36',
         'consumer_refs': 'No dedicated payload reader located in frozen scorer; generic readers remain unproven.',
         'consumer_gates': 'Producer requires an action with target_selection=OPPONENT_CHOOSES; emitted through _meta_atom(is_meta=True).',
         'action_view': 'Excluded by _METADATA_TYPES name filter, consistent with is_meta=True.',
         'missing_atom_default': 'No dedicated consumer default established; do not reuse declaration default.',
         'lua_migration_requirement': 'Prove selecting player, locations and choice obligation; do not equate this is_mandatory to trigger optionality or SetType.',
         'grade': '', 'status': 'text_contract_split_complete_lua_mapping_pending'}]
    csv_out(out / 'implicit-zone-contracts.csv', rows, list(rows[0]))
    csv_out(out / 'implicit-zone-instances.csv', instances, list(instances[0]))
    field_rows = [{'contract_id': c, 'field': f, 'value_json': v, 'instances': n,
                   'lua_status': 'unresolved'} for (c, f, v), n in sorted(domains.items())]
    csv_out(out / 'implicit-zone-fields.csv', field_rows, list(field_rows[0]))
    result = {'contracts': 2, 'instances': dict(counts), 'total_instances': len(instances),
              'intersection_card_ids': sorted(cards[DECL] & cards[META]),
              'status': 'split_contracts_defined_no_production_rename_no_Lua_equivalence_claim'}
    assert counts[DECL] == 1796 and counts[META] == 56
    write_json(out / 'implicit-summary.json', result)
    return result
