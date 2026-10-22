"""Mechanical closed-set derivation for the per-fact ownership review program.

Population, bound, skipped and residual are all derived from a run's own ledgers so
that "exhausted" is a checkable claim, not a stated one. The round verify asserts
bound ∪ skipped ⊆ population with no overlap and that the emitted residual artifact
matches the derivation byte-for-byte.
"""
import collections
import csv
import json

from .ownership import SKIPPED

REVIEWED_METHOD = 'manual_ownership_correspondence'


def read_csv(path):
    with open(path, encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def derive(bindings_path, differences_path):
    """Population = operation-path routes on both-cohort cards; split into bound/skipped/residual."""
    bindings = read_csv(bindings_path)
    cohorts = {r['card_id']: r['raw_cohort'] for r in read_csv(differences_path)}
    op_routes = collections.Counter(r['card_id'] for r in bindings if r['schedule'] == 'operation_call_path')
    population, bound, skipped = [], [], []
    for r in bindings:
        if r['schedule'] != 'operation_call_path' or cohorts.get(r['card_id']) != 'both':
            continue
        routes_per_card = op_routes[r['card_id']]
        group_count = min(len(json.loads(r['text_groups'])), 9)
        row = {'card_id': int(r['card_id']), 'fact_id': r['fact_id'], 'span': r['source_ref'].split('::')[1].split(':')[1],
               'routes_per_card': routes_per_card, 'candidate_groups': r['text_groups'],
               'binding_method': r['binding_method'], 'binding_status': r['binding_status']}
        population.append(row)
        if r['binding_method'] == REVIEWED_METHOD:
            bound.append(row)
        elif int(r['card_id']) in SKIPPED:
            skipped.append(row)
    bound_keys = {(r['card_id'], r['fact_id']) for r in bound}
    skipped_keys = {(int(r['card_id']), r['fact_id']) for r in skipped}
    assert not bound_keys & skipped_keys, bound_keys & skipped_keys
    reviewed_keys = bound_keys | skipped_keys
    residual = [r for r in population if (r['card_id'], r['fact_id']) not in reviewed_keys]
    shapes = collections.Counter((r['routes_per_card'], min(len(json.loads(r['candidate_groups'])), 9))
                                 for r in residual)
    return {'population': population, 'bound': bound, 'skipped': skipped, 'residual': residual,
            'shapes': {f'{k[0]}route_{k[1]}group': v for k, v in sorted(shapes.items())}}


def group_mismatches(bound_rows, routes):
    """fact→文本组的组值断言：META 只锁 AST 路径，交换同 span 两条绑定的组值须在此拦下。

    bound_rows: {(card_id, fact_id): row}，row 需含 text_groups（JSON，如 "[[1,2]]"）。
    返回 [(key, ledger_text_groups)]，空列表即全一致。
    """
    bad = []
    for key, group in routes.items():
        row = bound_rows.get(key)
        if row is None:
            bad.append((key, 'unbound'))
        elif json.loads(row['text_groups']) != [list(group)]:
            bad.append((key, row['text_groups']))
    return bad


def write_residual(path, derivation):
    fields = ['card_id', 'fact_id', 'span', 'routes_per_card', 'candidate_groups', 'binding_method', 'binding_status']
    rows = sorted(derivation['residual'], key=lambda r: (r['card_id'], r['fact_id']))
    with open(path, 'w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)
