"""Audit each frozen cohort card and preserve every candidate field comparison."""
import collections
import json
from ..common import csv_out, dumps, gz_out, read_lines, write_json
from ..lua_evidence import name, walk
from .classify import attribute, code_facts
from .fields import audit_pairs, unpaired_fields
from .graph import canonical, discover, function_map, library_functions
from .generated import generated_candidates, library_effects
from .reviews import review_for


def unowned_calls(script, facts):
    owned = {(f['source_path'], f['function'], f['span'], f['api']) for f in facts}
    for fn, definition in script['functions'].items():
        for jp, node, span, ancestors in walk(definition.get('body', {})):
            if node.get('node') != 'Call' or name(node.get('callee')) != 'Duel.Destroy':
                continue
            key = (script['source']['path'], canonical(fn), span, 'Duel.Destroy')
            if key not in owned:
                facts.append({'effect_ref': '', 'slot': 'unowned', 'root': canonical(fn),
                    'source_path': key[0], 'function': key[1], 'json_path': jp, 'span': span,
                    'source_sha256': script['source']['sha256'], 'mode': 'call', 'api': 'Duel.Destroy',
                    'args': node.get('args', []), 'call_chain': [], 'route': 'A',
                    'registered': False, 'effect_origin': 'unresolved'})


def audit(base, out):
    libraries = library_functions(base)
    helpers = library_effects(base)
    traces = {r['card_id']: r for r in read_lines(out / 'text-traces.jsonl.gz')}
    trace_sources = {cid: 'text-traces.jsonl.gz' for cid in traces}
    if (out / 'text-traces-extra.jsonl.gz').exists():
        extra_traces = {r['card_id']: r for r in read_lines(out / 'text-traces-extra.jsonl.gz')}
        traces.update(extra_traces)
        trace_sources.update({cid: 'text-traces-extra.jsonl.gz' for cid in extra_traces})
    write_json(out / 'text-trace-lineage.json', trace_sources)
    with gz_out(out / 'text-traces-resolved.jsonl.gz') as resolved:
        for cid, trace in sorted(traces.items()):
            resolved.write(dumps(trace) + '\n')
    trace_sources = {cid: 'text-traces-resolved.jsonl.gz' for cid in traces}
    cases, fields, counts, gaps_rows, facts_rows = [], [], collections.Counter(), [], []
    reviews = []
    with gz_out(out / 'card-evidence.jsonl.gz') as evidence:
        for i, card in enumerate(read_lines(out / 'cards.jsonl.gz'), 1):
            cid, script, trace = card['card_id'], card['script'], traces[card['card_id']]
            if not trace['hash_matches'] or trace['error']:
                raise ValueError(f'Unstable text trace: {cid}')
            extra = generated_candidates(script, libraries, helpers) if script else []
            effects, facts, gaps = discover(script, libraries, extra) if script else ([], [], [])
            card_fields = []
            if script:
                unowned_calls(script, facts)
                functions = function_map(script, libraries)
                for effect in effects:
                    for role, fn in effect['slots'].items():
                        if fn.startswith('inline/'):
                            setter = {'operation': 'SetOperation', 'cost': 'SetCost', 'target': 'SetTarget',
                                      'condition': 'SetCondition', 'value': 'SetValue'}[role]
                            functions[fn] = (script['source']['path'], script['source']['sha256'], effect['attrs'][setter][0])
                card_fields = audit_pairs(card, effects, facts, functions)
            fields.extend(card_fields or unpaired_fields(card, effects, facts))
            primary, why, status, findings = attribute(card, trace, effects, facts, gaps)
            machine_reason = primary
            review = review_for(cid)
            if review:
                assert card['raw']['side'] == 'text_only_raw'
                primary, why, status = review['primary_reason'], [review['explanation']], review['status']
                review.update(text_trace_ref=f'{trace_sources[cid]}#card_id={cid}',
                              code_evidence_ref=f'card-evidence.jsonl.gz#card_id={cid}',
                              registered_codes=dumps(code_facts(effects)))
                reviews.append(review)
            record = {'card_id': cid, 'card_name': card['raw']['card_name'], 'raw_cohort': card['raw']['side'],
                'primary_reason': primary, 'attribution_status': status, 'reason': dumps(why),
                'machine_reason': machine_reason,
                'additional_findings': dumps(findings), 'text_DESTROY_instances': card['types'].get('DESTROY', 0),
                'text_DESTROY_MASS_instances': card['types'].get('DESTROY_MASS', 0),
                'destroy_paths': sum(f.get('api') == 'Duel.Destroy' and f['mode'] == 'call' for f in facts),
                'helper_paths': sum(f['route'] == 'B' for f in facts), 'callback_gaps': len(gaps),
                'whole_effect_equivalent': None, 'grade': '',
                'evidence_ref': f'card-evidence.jsonl.gz#card_id={cid}',
                'field_audit_ref': f'destroy-field-audit.csv#card_id={cid}',
                'decision': 'exclude_missing_same_ID_script' if not script else 'retain_evidence_do_not_migrate_scores'}
            cases.append(record)
            counts[card['raw']['side'], primary] += 1
            for n, fact in enumerate(facts):
                fact['fact_id'] = f'D{cid}.{n}'
                facts_rows.append({'fact_id': fact['fact_id'], 'card_id': cid,
                    'api': fact['api'], 'effect_ref': fact['effect_ref'], 'slot': fact['slot'],
                    'source_path': fact['source_path'], 'function': fact['function'], 'span': fact['span'],
                    'json_path': fact['json_path'], 'route': fact['route'], 'mode': fact['mode'],
                    'registered': fact['registered'], 'args': dumps(fact['args']),
                    'call_chain': dumps(fact['call_chain']), 'target_provenance': dumps(fact.get('target_provenance')),
                    'status': 'source_fact_not_whole_atom_equivalence'})
            gaps_rows += [{'card_id': cid, **g} for g in gaps]
            evidence.write(dumps({'card_id': cid, 'case': record, 'raw_text': card.get('text'),
                                  'text_trace': trace, 'effects': effects, 'lua_facts': facts,
                                  'callback_gaps': gaps, 'registered_code_facts': code_facts(effects)}) + '\n')
            if i % 500 == 0:
                print(f'semantic inventory {i}/3375', flush=True)
    csv_out(out / 'differences.csv', cases, list(cases[0]))
    csv_out(out / 'destroy-field-audit.csv', fields, list(fields[0]))
    csv_out(out / 'destroy-semantic-evidence.csv', facts_rows, list(facts_rows[0]))
    csv_out(out / 'manual-reviews.csv', reviews, list(reviews[0]))
    columns = sorted({k for r in gaps_rows for k in r})
    csv_out(out / 'unresolved-callbacks.csv', [{k: r.get(k, '') for k in columns} for r in gaps_rows], columns)
    result = {'status': 'draft_not_accepted', 'cards': len(cases), 'field_audit_rows': len(fields),
              'field_comparisons': sum(not r['pair_id'].endswith('/unpaired') for r in fields),
              'field_statuses': dict(collections.Counter(r['status'] for r in fields)),
              'attributions': [{'cohort': cohort, 'reason': reason, 'cards': n}
                               for (cohort, reason), n in sorted(counts.items())],
              'whole_effect_equivalent_cards': None, 'whole_effect_equivalence_established_count': 0,
              'callback_gaps': len(gaps_rows), 'source_fact_rows': len(facts_rows),
              'field_audit_cards': len({r['card_id'] for r in fields}),
              'both_field_audit_cards': len({r['card_id'] for r in fields if r['cohort'] == 'both'}),
              'candidate_field_conflict_cards': len({r['card_id'] for r in fields if r['status'] == 'candidate_value_conflict'}),
              'candidate_field_conflict_cards_by_cohort': {cohort: len({r['card_id'] for r in fields
                  if r['cohort'] == cohort and r['status'] == 'candidate_value_conflict'})
                  for cohort in ['both', 'text_only_raw', 'lua_only_raw']},
              'unresolved_text_origins': sum(a['producer'] == 'unresolved' for t in traces.values() for a in t.get('atoms', []))}
    result['unresolved_exact_DESTROY_origins'] = sum(a['producer'] == 'unresolved' and a['type'] == 'DESTROY'
        for t in traces.values() for a in t.get('atoms', []))
    write_json(out / 'destroy-summary.json', result)
    from .pair_reviews import emit
    result['field_reviews'] = emit(out)
    write_json(out / 'destroy-summary.json', result)
    return result
