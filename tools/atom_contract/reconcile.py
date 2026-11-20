"""Raw DESTROY differences are deliberately separate from semantic differences."""
import collections
import csv
from .common import csv_out, dumps


def destroy_raw(out, text_cards):
    path = out / 'destroy-evidence.csv'
    if not path.exists():
        return
    evidence = list(csv.DictReader(path.open(encoding='utf-8', newline='')))
    by_card = collections.defaultdict(list)
    for i, row in enumerate(evidence, 2):
        if row['card_id']:
            by_card[int(row['card_id'])].append({**row, 'csv_line': i})
    alignment = {int(r['card_id']): r for r in csv.DictReader(
        (out / 'card-alignment.csv').open(encoding='utf-8', newline=''))}
    left, right, rows = text_cards.get('DESTROY', set()), set(by_card), []
    for cid in sorted(left | right):
        ev, card = by_card[cid], alignment.get(cid, {})
        both = cid in left and cid in right
        role_set = set()
        for e in ev:
            role_set |= {r['slot'] for r in __import__('json').loads(e['effect_routes'])}
        reason = 'pool_identity_missing_script' if cid in left and card.get('in_script') != 'True' else 'unresolved'
        rows.append({'type': 'DESTROY', 'card_id': cid, 'card_name': card.get('name', ''),
                     'comparison': 'raw_Duel.Destroy_source_calls_vs_exact_text_DESTROY',
                     'side': 'both' if both else 'text_only_raw' if cid in left else 'lua_only_raw',
                     'text_present': cid in left, 'raw_api_present': cid in right,
                     'lua_roles': dumps(sorted(role_set)),
                     'evidence_refs': dumps([f'destroy-evidence.csv:{e["csv_line"]}' for e in ev]),
                     'primary_reason': reason, 'decision': '',
                     'status': 'unresolved_field_equivalence' if both else 'unresolved_semantic_attribution',
                     'note': 'DESTROY_MASS is a separate text type. No call absence implies grade C; '
                             'cost/operation, targets, quantity, scope, event and frequency remain to verify.'})
    csv_out(out / 'destroy-raw-differences.csv', rows, list(rows[0]) if rows else
            ['type', 'card_id', 'comparison', 'side', 'primary_reason', 'status'])
    decisions = []
    for t, definition, direction in [
        ('MENTIONS_CARD_NAME', 'Text-level quoted name/archetype mentions', 'retire_text_wording_or_define_proven_script_reference'),
        ('TIMING_WORD', 'Text connective/timing wording', 'retire_wording_and_separately_define_proven_order_or_event'),
        ('MANDATORY', 'Parser mandatory/optional payload', 'evaluate_SetType_event_and_effect_kind_before_redefinition'),
        ('CHAIN', 'Parser chain participation payload', 'split_chain_participation_speed_and_response_constraints')]:
        decisions.append({'type': t, 'grade': '', 'old_definition': definition,
                          'proposed_direction': direction, 'decision': '', 'replacement': '',
                          'consumer_impact_ref': f'atom-contract.csv#type={t}',
                          'status': 'candidate_pending_evidence_not_C',
                          'reason': 'No completed exclusion of Lua/helper routes; no final C ruling.'})
    csv_out(out / 'decisions.csv', decisions, list(decisions[0]))
