"""Index existing observations and validate the independently reviewed baseline."""
import collections
import csv
import hashlib
import json
import pathlib
from ..common import dumps, gz_out, read_lines, ro, sha, write_json
from ..snapshot import check_frozen


def read_csv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def prepare(base, out):
    check_frozen(base)
    manifest = json.loads((base / 'manifest.json').read_text(encoding='utf-8'))
    for name, entry in manifest['artifacts'].items():
        if sha(base / name) != entry['sha256']:
            raise ValueError(f'Baseline artifact mismatch: {name}')
    out.mkdir(parents=True, exist_ok=True)
    rows = read_csv(base / 'destroy-raw-differences.csv')
    by_id = {int(r['card_id']): {'raw': r, 'atoms': [], 'groups': {}, 'types': collections.Counter(),
                               'hash': hashlib.sha256()} for r in rows}
    for card in read_lines(base / 'raw-text.jsonl.gz'):
        if card['card_id'] in by_id:
            by_id[card['card_id']]['text'] = card
    implicit = []
    relevant = {'DESTROY', 'DESTROY_MASS', 'COSTS', 'TARGETS_HOW', 'MANDATORY', 'CHAIN',
                'FREQUENCY_RESTRICTION', 'SPELL_SPEED', 'NEGATE_EFFECT_AND_DESTROY',
                'NEGATE_ACTIVATION_AND_DESTROY', 'SELF_DESTRUCT_AS_CONSEQUENCE'}
    for atom in read_lines(base / 'instances.jsonl.gz'):
        if atom['type'] == 'IMPLICIT_ZONE_OPERATION':
            implicit.append(atom)
        if atom['card_id'] not in by_id:
            continue
        card = by_id[atom['card_id']]
        card['hash'].update((dumps(atom) + '\n').encode('utf-8'))
        card['types'][atom['type']] += 1
        group = f'{atom["row"]}:{atom["effect_id"]}'
        card['groups'].setdefault(group, []).append(atom['type'])
        if atom['type'] in relevant or atom['type'].startswith('TRIGGER_'):
            card['atoms'].append(atom)
    conn = ro(base / 'inputs/script_model/_out/v2.sqlite3')
    with gz_out(out / 'cards.jsonl.gz') as target:
        for cid, card in sorted(by_id.items()):
            row = conn.execute('SELECT json,sha256,status FROM v2_script WHERE path=?',
                               (f'script/c{cid}.lua',)).fetchone()
            card.update(card_id=cid, instance_sha256=card.pop('hash').hexdigest(),
                        script=json.loads(row[0]) if row else None,
                        script_sha256=row[1] if row else '', v2_status=row[2] if row else 'missing')
            target.write(dumps(card) + '\n')
    conn.close()
    with gz_out(out / 'implicit-instances.jsonl.gz') as target:
        for atom in implicit:
            target.write(dumps(atom) + '\n')
    result = {'baseline_dir': str(base), 'baseline_manifest_sha256': sha(base / 'manifest.json'),
              'baseline_artifacts_verified': len(manifest['artifacts']),
              'raw_cohorts': dict(collections.Counter(r['side'] for r in rows)),
              'missing_scripts': sum(card['script'] is None for card in by_id.values()),
              'cards': len(rows), 'implicit_instances': len(implicit), 'status': 'prepared'}
    assert result['raw_cohorts'] == {'both': 1979, 'text_only_raw': 720, 'lua_only_raw': 676}
    assert result['missing_scripts'] == 124
    write_json(out / 'baseline.json', result)
    return result
