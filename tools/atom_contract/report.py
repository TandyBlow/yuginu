"""Build an explicitly incomplete contract from measured text instances and AST references."""
import collections
import csv
import dataclasses
import json
import sys
from .common import csv_out, dumps, encode, gz_out, read_lines, sha, write_json

MAIN_COLUMNS = ('type kind text_cards text_instances positive_instances zero_instances negative_instances '
                'fields_ref producer_refs consumer_refs grade evidence_routes lua_evidence helper_refs '
                'lua_candidate_cards lua_confirmed_cards both_cards text_only_cards lua_only_cards '
                'unresolved_cards diff_ref decision replacement status').split()


def build_report(root, out):
    sys.path.insert(0, str(out / 'inputs/scorer'))
    from model.card import AtomEffect
    defaults = {}
    for field in dataclasses.fields(AtomEffect):
        value = field.default
        if value is dataclasses.MISSING and field.default_factory is not dataclasses.MISSING:
            value = field.default_factory()
        defaults[field.name] = '<required>' if value is dataclasses.MISSING else dumps(encode(value))
    refs = list(csv.DictReader((out / 'code-refs.csv').open(encoding='utf-8', newline='')))
    producers, consumers, generic, writes = (collections.defaultdict(list) for _ in range(4))
    typed_fields = collections.defaultdict(list)
    for ref in refs:
        ts = json.loads(ref['types'])
        if ref['role'] in ['constructor', 'meta_factory', 'semantic_factory_tuple', 'type_reassignment']:
            for t in ts:
                producers[t].append(ref['ref_id'])
        if ref['role'] == 'constructor_value':
            for t in ts:
                typed_fields[t, ref['field']].append(ref['ref_id'])
        if ref['role'] in ['typed_helper_read', 'literal_key_candidate', 'type_pattern']:
            for t in ts:
                consumers[t].append(ref['ref_id'])
        if ref['role'] == 'read':
            generic[ref['field']].append(ref['ref_id'])
        if ref['role'] in ['write', 'field_assignment', 'type_reassignment']:
            writes[ref['field']].append(ref['ref_id'])
    types = json.loads((out / 'code-types.json').read_text(encoding='utf-8'))
    code_types = set(types)
    history = {}
    if (out / 'historical-types.csv').exists():
        for r in csv.DictReader((out / 'historical-types.csv').open(encoding='utf-8', newline='')):
            if r['source_file'] == 'pool_dump.txt':
                history.setdefault(r['type'], set()).add(r['kind'])
        for t, kinds_ in history.items():
            types.setdefault(t, sorted(kinds_))
    row_sets = collections.defaultdict(set)
    stats, cards, kinds, domains, strata = (collections.defaultdict(collections.Counter),
        collections.defaultdict(set), collections.defaultdict(set),
        collections.defaultdict(collections.Counter), collections.Counter())
    for atom in read_lines(out / 'instances.jsonl.gz'):
        t, fields = atom['type'], atom['fields']
        base, kind = fields['base_value'], 'meta' if atom['is_meta'] else 'action'
        cards[t].add(atom['card_id'])
        row_sets[t].add(atom['row'])
        kinds[t].add(kind)
        stats[t]['instances'] += 1
        stats[t]['positive' if base > 0 else 'negative' if base < 0 else 'zero'] += 1
        strata[t, kind, atom['row'], fields['sub_type']] += 1
        for field, value in fields.items():
            domains[t, field][dumps(value)] += 1
    fields_rows = []
    with gz_out(out / 'field-values.jsonl.gz') as target:
        for t in sorted(types.keys() | stats.keys()):
            for field in sorted(defaults.keys() | {f for at, f in domains if at == t}):
                values = domains[t, field]
                default = defaults.get(field, '<dynamic_attribute>')
                observed = sum(values.values())
                for value, n in sorted(values.items()):
                    target.write(dumps({'type': t, 'field': field, 'value': json.loads(value), 'count': n}) + '\n')
                fields_rows.append({'type': t, 'field': field, 'default_json': default,
                    'observations': observed, 'distinct_values': len(values),
                    'nondefault_instances': observed - values.get(default, 0),
                    'top_values_json': dumps(values.most_common(5)),
                    'constructor_refs': dumps(sorted(typed_fields[t, field])),
                    'possible_overwrite_refs': dumps(sorted(writes[field])),
                    'generic_consumer_refs': dumps(sorted(generic[field])),
                    'typed_consumer_refs': dumps(sorted(consumers[t])) if field == 'declaration_payload' else '[]',
                    'value_domain_ref': f'field-values.jsonl.gz#type={t}&field={field}',
                    'lua_field_evidence': '', 'status': 'unresolved_lua_and_indirect_consumers'})
    assign_typed_consumers(fields_rows, refs)
    csv_out(out / 'fields.csv', fields_rows, list(fields_rows[0]))
    observed_types = set(stats)
    rows = []
    for t in sorted(types.keys() | stats.keys()):
        s = stats[t]
        row = dict.fromkeys(MAIN_COLUMNS, '')
        row.update(type=t, kind='|'.join(sorted(kinds[t] or types.get(t, []))),
                   text_cards=len(cards[t]), text_instances=s['instances'],
                   positive_instances=s['positive'], zero_instances=s['zero'], negative_instances=s['negative'],
                   fields_ref=f'fields.csv#type={t}', producer_refs=dumps(sorted(producers[t])),
                   consumer_refs=dumps(sorted(consumers[t])),
                   status='draft_text_inventory')
        if t == 'DESTROY' and (out / 'destroy-evidence.csv').exists():
            ev = list(csv.DictReader((out / 'destroy-evidence.csv').open(encoding='utf-8', newline='')))
            row['lua_candidate_cards'] = len({r['card_id'] for r in ev if r['card_id']})
            row['lua_evidence'] = 'destroy-evidence.csv'
            row['diff_ref'] = 'destroy-raw-differences.csv'
            row['unresolved_cards'] = len(cards[t] | {int(r['card_id']) for r in ev if r['card_id']})
        rows.append(row)
    csv_out(out / 'atom-contract.csv', rows, MAIN_COLUMNS)
    csv_out(out / 'frequency-strata.csv', [dict(type=t, kind=k, row=r, sub_type=s, instances=n)
            for (t, k, r, s), n in sorted(strata.items())], ['type', 'kind', 'row', 'sub_type', 'instances'])
    summary = {'types': len(rows), 'observed_types': len(observed_types),
               'observed_action_types': sum('action' in v for v in kinds.values()),
               'observed_meta_types': sum('meta' in v for v in kinds.values()),
               'kind_conflicts': sorted(t for t, v in kinds.items() if len(v) > 1),
               'zero_frequency_types': [r['type'] for r in rows if r['text_instances'] == 0],
               'observed_without_static_producer': sorted(observed_types - code_types),
               'historical_types': len(history),
               'historical_not_observed': sorted(history.keys() - observed_types),
               'newly_observed_vs_history': sorted(observed_types - history.keys()),
               'historical_without_current_static_producer': sorted(history.keys() - code_types),
               'observed_rows': {t: sorted(v) for t, v in sorted(row_sets.items())},
               'instances': sum(s['instances'] for s in stats.values()),
               'positive_instances': sum(s['positive'] for s in stats.values()),
               'zero_instances': sum(s['zero'] for s in stats.values()),
               'negative_instances': sum(s['negative'] for s in stats.values()),
               'field_rows': len(fields_rows), 'status': 'draft_not_accepted'}
    write_json(out / 'contract-summary.json', summary)
    from .reconcile import destroy_raw
    destroy_raw(out, cards)
    from .report_text import write_report
    write_report(out, summary)
    warning_rows = []
    for card in read_lines(out / 'card-results.jsonl.gz'):
        for warning, count in sorted(collections.Counter(card['warnings']).items()):
            warning_rows.append({'card_id': card['card_id'], 'card_name': card.get('card_name', ''),
                                 'warning': warning, 'count': count, 'status': 'parser_warning_preserved'})
    csv_out(out / 'parse-warnings.csv', warning_rows, ['card_id', 'card_name', 'warning', 'count', 'status'])
    # Publish review copies only after all report generation succeeded.
    import shutil
    dest = root / 'docs/tasks/atom-contract-v2'
    for name in ['fields.csv', 'destroy-raw-differences.csv', 'decisions.csv', 'report.md', 'type-changes.csv']:
        if (out / name).exists():
            shutil.copyfile(out / name, dest / name)
    shutil.copyfile(out / 'atom-contract.csv', root / 'atom-contract.csv')
    return summary


def assign_typed_consumers(rows, refs):
    by_field = collections.defaultdict(list)
    for ref in refs:
        if ref['role'] not in ['typed_helper_read', 'literal_key_candidate', 'type_pattern']:
            continue
        field = 'declaration_payload' if ref['role'] == 'typed_helper_read' else 'type'
        for t in json.loads(ref['types']):
            by_field[t, field].append(ref['ref_id'])
    for row in rows:
        row['typed_consumer_refs'] = dumps(sorted(by_field[row['type'], row['field']]))
