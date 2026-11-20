"""Derived route, local binding and field ledgers, without mutating approved runs."""
import collections
import json
from ..common import csv_out, dumps, gz_out, read_lines, ro, write_json
from ..destroy.graph import function_map, library_functions
from script_model.consume.constants import load_constants
from .bindings import decisions
from .fields import emit
from .flow import context
from .observed import callback_matches, effects, schedule
from .reviews116 import REVIEWS, review
from .resolutions import emit as resolutions


def audit(base, prior, out):
    resolutions(base, out)
    libraries = library_functions(base)
    db = ro(base / 'inputs/script_model/_out/v2.sqlite3')
    constants = load_constants(json.loads(db.execute(
        "SELECT json FROM v2_script WHERE path='script/constant.lua'").fetchone()[0]))
    db.close()
    evidences = {r['card_id']: r for r in read_lines(prior / 'card-evidence.jsonl.gz')}
    assembly = {r['card_id']: r for r in read_lines(out / 'assembly.jsonl.gz')}
    all_bindings, all_routes, all_fields, reviews, differences, coverage = [], [], [], [], [], []
    physical, native_status = set(), collections.Counter()
    with gz_out(out / 'effect-evidence.jsonl.gz') as stream, gz_out(out / 'review116-dossiers.jsonl.gz') as dossiers:
        for card in read_lines(prior / 'cards.jsonl.gz'):
            cid = card['card_id']
            evidence = evidences[cid]
            functions = function_map(card['script'], libraries) if card['script'] else {}
            native = effects(assembly[cid]) if cid in assembly else []
            native_status[assembly[cid]['status'] if cid in assembly else 'missing_script'] += 1
            by_ref = {e['effect_ref']: e for e in evidence['effects']}
            for fact in evidence['lua_facts']:
                definition = functions.get(fact['function'], ('', '', {}))[2]
                fact['control_context_v2'] = context(definition.get('body', {}), fact['json_path'])
                fact['schedule_v2'] = schedule(fact)
                fact['native_callback_candidates'] = callback_matches(fact, native, cid)
                fact['native_mapping_status'] = ('callback_family_observed' if fact['native_callback_candidates']
                    else 'unresolved_closure_or_deferred_or_not_initialized')
                if fact['mode'] == 'call':
                    physical.add((fact['source_path'], fact['function'], fact['span'], fact['api']))
                all_routes.append({'card_id': cid, 'fact_id': fact['fact_id'], 'api': fact['api'],
                    'source_path': fact['source_path'], 'function': fact['function'], 'span': fact['span'],
                    'json_path': fact['json_path'], 'sha256': fact['source_sha256'], 'slot': fact['slot'],
                    'schedule': fact['schedule_v2'], 'control_context': dumps(fact['control_context_v2']),
                    'native_status': fact['native_mapping_status'],
                    'native_refs': dumps([e['runtime_ref'] for e in fact['native_callback_candidates']]),
                    'source_effect_ref': fact['effect_ref'], 'whole_effect_equivalent': None})
            binds = decisions(card, evidence, functions)
            facts_by_id = {f['fact_id']: f for f in evidence['lua_facts']}
            card_fields = []
            for binding in binds:
                if binding['binding_status'] == 'unresolved':
                    continue
                fact = facts_by_id[binding['fact_id']]
                card_fields += emit(binding, fact, by_ref.get(fact['effect_ref'], {}),
                                    fact['native_callback_candidates'], constants, card, functions)
            all_fields += card_fields
            all_bindings += binds
            local = review(card, evidence) if cid in REVIEWS else None
            if local:
                local['evidence_ref'] = f'review116-dossiers.jsonl.gz#card_id={cid}'
                reviews.append(local)
                source_functions = {fn: definition for fn, (path, digest, definition) in functions.items()
                                    if fn in {f['function'] for f in evidence['lua_facts']}}
                dossiers.write(dumps({'card_id': cid, 'review': local, 'script': card['script'],
                    'text_trace': evidence['text_trace'], 'lua_facts': evidence['lua_facts'],
                    'native_effects': native, 'source_functions': source_functions}) + '\n')
            record = dict(evidence['case'])
            record.update(round2_status='draft_contract_open',
                local_correspondence_routes=sum(b['binding_status'] != 'unresolved' for b in binds),
                unresolved_ownership_routes=sum(b['binding_status'] == 'unresolved' for b in binds),
                initialization_status='observed' if cid in assembly else 'missing_script',
                review116_kind=local['review_kind'] if local else '',
                round2_evidence_ref=f'effect-evidence.jsonl.gz#card_id={cid}')
            if cid == 1340142:
                record.update(primary_reason='frozen_script_negates_summon_without_effect_destruction',
                              attribution_status='main_cause_closed_local_rule_disagreement')
            elif cid == 33407125:
                record.update(primary_reason='external_card_operations_call_shared_labrynth_helper',
                              attribution_status='main_cause_closed_helper_ingress_proved')
            differences.append(record)
            coverage.append({'card_id': cid, 'cohort': record['raw_cohort'],
                'prior_reason': evidence['case']['primary_reason'], 'lua_source_routes': len(binds),
                'local_correspondence_routes': record['local_correspondence_routes'],
                'unresolved_ownership_routes': record['unresolved_ownership_routes'],
                'field_proof_rows': len(card_fields), 'initialization_status': record['initialization_status'],
                'whole_contract_status': 'unavailable_script' if not card['script'] else 'open'})
            stream.write(dumps({'card_id': cid, 'case': record, 'text_trace': evidence['text_trace'],
                'source_effects': evidence['effects'], 'lua_facts': evidence['lua_facts'],
                'native_effects': native, 'bindings': binds, 'callback_gaps': evidence['callback_gaps']}) + '\n')
    for filename, rows in [('routes.csv', all_routes), ('bindings.csv', all_bindings), ('field-proofs.csv', all_fields),
                           ('review116.csv', reviews), ('differences.csv', differences), ('scope-ledger.csv', coverage)]:
        csv_out(out / filename, rows, list(rows[0]))
    summary = {'status': 'draft_DESTROY_not_closed', 'cards': len(coverage),
        'initialization_status': dict(native_status), 'route_rows': len(all_routes),
        'physical_source_calls': len(physical), 'binding_rows': len(all_bindings),
        'binding_methods': dict(collections.Counter(b['binding_method'] for b in all_bindings)),
        'binding_statuses': dict(collections.Counter(b['binding_status'] for b in all_bindings)),
        'schedule_counts': dict(collections.Counter(r['schedule'] for r in all_routes)),
        'field_proof_rows': len(all_fields), 'review116_cards': len(reviews),
        'review116_statuses': dict(collections.Counter(r['status'] for r in reviews)),
        'scope_counts': {reason: {'cards': len(rows), 'local_anchor_cards': sum(r['local_correspondence_routes'] > 0 for r in rows),
                                 'unanchored_source_routes': sum(r['unresolved_ownership_routes'] for r in rows),
                                 'whole_contracts_open': len(rows)}
            for reason in sorted({r['prior_reason'] for r in coverage})
            if (rows := [r for r in coverage if r['prior_reason'] == reason])},
        'both_cards_with_local_anchors': sum(r['cohort'] == 'both' and r['local_correspondence_routes'] > 0 for r in coverage),
        'main_attribution_cases_closed': [1340142, 33407125], 'whole_contracts_accepted': 0}
    write_json(out / 'summary.json', summary)
    return summary
