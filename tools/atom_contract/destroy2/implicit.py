"""Separate Lua evidence for declaration hints and effect-level choosing players."""
import collections
import csv
import json
from ..common import csv_out, dumps, ro, write_json
from ..lua_evidence import walk, name
from ..destroy.targets import describe
from .flow import context

METHODS = {'Select', 'FilterSelect', 'RandomSelect', 'CancelableSelect',
           'SelectWithSumGreater', 'SelectWithSumEqual', 'SelectSubGroup'}
APIS = {'Duel.SelectMatchingCard', 'Duel.SelectTarget', 'Duel.SelectReleaseGroup',
        'Duel.DiscardHand', 'Duel.SelectOption', 'Duel.SelectYesNo', 'Duel.SelectEffectYesNo'}
OPP = {'node': 'BinOp', 'op': '-', 'lhs': {'node': 'Lit', 'value': 1}, 'rhs': {'node': 'Name', 'id': 'tp'}}


def collect(script):
    records = []
    for fn, definition in script['functions'].items():
        for jp, node, span, ancestors in walk(definition.get('body', {})):
            api = name(node.get('callee'))
            kind = node.get('node')
            method = node.get('method')
            if not (kind == 'Call' and api in APIS or kind == 'Invoke' and method in METHODS):
                continue
            args = node.get('args', [])
            selector = args[0] if args else None
            records.append({'source_path': script['source']['path'], 'sha256': script['source']['sha256'],
                'function': fn, 'json_path': jp, 'span': span, 'api': api if kind == 'Call' else method,
                'first_argument': selector, 'first_arg_is_1_minus_tp': selector == OPP,
                'args': args, 'receiver': node.get('obj'),
                'population_descriptor': describe(node, definition, {'slots': {}}, {}, span),
                'control_context': context(definition.get('body', {}), jp)})
    return records


def emit(base, prior, out):
    instances = list(csv.DictReader((prior / 'implicit-zone-instances.csv').open(encoding='utf-8')))
    db = ro(base / 'inputs/script_model/_out/v2.sqlite3')
    cdb = ro(base / 'inputs/cards.cdb')
    catalog, scripts, rows, source_rows = {}, {}, [], []
    for cid in sorted({int(r['card_id']) for r in instances}):
        record = db.execute('SELECT json FROM v2_script WHERE path=?', (f'script/c{cid}.lua',)).fetchone()
        scripts[cid] = json.loads(record[0]) if record else None
        catalog[cid] = collect(scripts[cid]) if record else []
        for index, fact in enumerate(catalog[cid]):
            source_rows.append({'card_id': cid, 'selector_id': f'I{cid}.{index}',
                                **{k: dumps(v) if isinstance(v, (dict, list)) else v for k, v in fact.items()}})
    for atom in instances:
        cid = int(atom['card_id'])
        facts = catalog[cid]
        candidate = [f'I{cid}.{i}' for i, f in enumerate(facts) if f['first_arg_is_1_minus_tp']]
        status = 'missing_script' if scripts[cid] is None else (
            'selector_candidates_effect_binding_unresolved' if candidate else 'helper_engine_or_nonselector_semantics_unresolved')
        if atom['contract_id'].endswith('DECLARATION_ZONE') and scripts[cid]:
            status = 'card_keyword_hint_not_an_effect_precondition_proof'
        rows.append({**atom, 'lua_status': status, 'opponent_first_argument_candidates': dumps(candidate),
            'all_selector_facts': len(facts), 'grade': '', 'whole_contract_equivalent': None,
            'binding_rule': 'No text effect number/Stringid shortcut; first API argument and population owner are distinct fields.'})
    csv_out(out / 'implicit-lua-instances.csv', rows, list(rows[0]))
    csv_out(out / 'implicit-lua-selectors.csv', source_rows, list(source_rows[0]))
    reviews = []
    for cid, fn, statement, status in [
        (14613029, 'c14613029.operation', 'Opponent selects one member of the previously targeted group; selecting player is distinct from source-targeting player.', 'local_selector_correspondence'),
        (13532663, 'c13532663.operation', 'SelectMatchingCard first argument is 1-tp; the operation exchanges control after selection.', 'local_selector_correspondence'),
        (57902193, 'c57902193.activate', 'SelectMatchingCard(1-tp,...,tp,LOCATION_GRAVE,0,...): opponent chooses from OWN graveyard, not opponent graveyard.', 'population_owner_must_be_separate'),
        (74191942, 'c74191942.activate', 'tp chooses five from own deck; 1-tp chooses one from that group. The two choices belong to one operation.', 'two_selection_stages'),
        (73640163, 'c73640163.sptg', 'Opponent is the event reason player in cfilter. The target chooser is tp and population is own graveyard; spop has discard/self-revival processing, no opponent chooser.', 'false_opponent_choice_hint_local_clause'),
        (24181936, 'c24181936.atkop1', 'Creates EFFECT_PATRICIAN_OF_DARKNESS with player target range (1,0); this is an engine attack-choice rule, not a Group.Select population.', 'engine_attack_choice_contract_pending'),
        (51826619, 's.initial_effect', 'EFFECT_PATRICIAN_OF_DARKNESS has target range (0,1) and podcond; do not copy the opponent-choice direction from text keywords.', 'engine_attack_choice_contract_pending'),
        (66961194, 'c66961194.initial_effect', 'EFFECT_PATRICIAN_OF_DARKNESS has target range (0,1) and podcond; card-selection fields cannot represent this without an attack-choice contract.', 'engine_attack_choice_contract_pending')]:
        assert fn in scripts[cid]['functions']
        raw = cdb.execute('SELECT name,desc FROM texts WHERE id=?', (cid,)).fetchone()
        reviews.append({'card_id': cid, 'card_name': raw[0], 'function': fn, 'statement': statement,
            'status': status, 'raw_text': raw[1], 'source_sha256': scripts[cid]['source']['sha256'],
            'source_ref': f'inputs/script.zip::script/c{cid}.lua', 'whole_contract_equivalent': None})
    csv_out(out / 'implicit-lua-reviews.csv', reviews, list(reviews[0]))
    proposals = [
        {'contract_id': 'IMPLICIT_ZONE_OPERATION/DECLARATION_ZONE',
         'old_definition': 'Whole-card zone keyword hint used in scoring discounts.',
         'proposed_definition': 'Per-effect activation availability predicates, with player, location, filter, minimum and source condition/cost/target slot.',
         'consumer_change': 'Retire the card-wide keyword discount after per-instance adjudication; consume proven predicates only.',
         'status': 'replacement_proposed_per_instance_adjudication_pending', 'grade': ''},
        {'contract_id': 'IMPLICIT_ZONE_OPERATION/EFFECT_OPPONENT_CHOICE',
         'old_definition': 'Opponent-choice text hint with zones and first-50-character 必须 flag.',
         'proposed_definition': 'Separate choosing player, population owner/location, bounds, stage, optional/cancel guards and engine attack-choice effects.',
         'consumer_change': 'No dedicated payload consumer established in frozen scorer; do not map is_mandatory to SetType.',
         'status': 'Lua_source_contract_split_proposed_ownership_and_engine_contracts_pending', 'grade': ''}]
    csv_out(out / 'implicit-lua-contracts.csv', proposals, list(proposals[0]))
    summary = {'instances': len(rows), 'contracts': dict(collections.Counter(r['contract_id'] for r in rows)),
        'lua_statuses': dict(collections.Counter(r['lua_status'] for r in rows)),
        'source_selector_facts': len(source_rows), 'manual_local_reviews': len(reviews),
        'status': 'Lua_correspondences_not_accepted_no_blanket_C_decision'}
    write_json(out / 'implicit-lua-summary.json', summary)
    db.close()
    cdb.close()
    return summary
