"""Mechanical invariants, frozen-parser replay, artifact hashes and acceptance gates."""
import collections
import csv
import dataclasses
import json
import pathlib
import shutil
from .common import dumps, read_lines, ro, sha, write_json
from .snapshot import check_frozen


def verify(root, out):
    check_frozen(out)
    expected, rows, counts, seen = collections.Counter(), collections.Counter(), collections.Counter(), set()
    observed, all_ids = set(), set()
    # Replay stratified examples after the full scan, rather than just trusting aggregate totals.
    replay = {}
    with (out / 'card-alignment.csv').open(encoding='utf-8', newline='') as f:
        alignment = list(csv.DictReader(f))
    alias_samples = {int(r['card_id']) for r in alignment if int(r['alias']) != 0}
    alias_sample = min(alias_samples)
    conn = ro(out / 'inputs/cards.cdb')
    pend_sample = conn.execute('SELECT min(id) FROM datas WHERE type & 16777216 != 0').fetchone()[0]
    conn.close()
    required_ids = {alias_sample, pend_sample}
    for atom in read_lines(out / 'instances.jsonl.gz'):
        key = (atom['card_id'], atom['row'], atom['ordinal'])
        assert key not in seen, key
        seen.add(key)
        observed.add(atom['type'])
        all_ids.add(atom['card_id'])
        expected[atom['card_id'], atom['row']] += 1
        rows[str(atom['row'])] += 1
        t, v = atom['type'], atom['fields']['base_value']
        counts[t, 'all'] += 1
        counts[t, 'positive' if v > 0 else 'negative' if v < 0 else 'zero'] += 1
        if len(replay) < 12 or atom['card_id'] in replay or atom['card_id'] in required_ids:
            replay.setdefault(atom['card_id'], []).append(atom)
    per_card = list(read_lines(out / 'card-results.jsonl.gz'))
    empty_sample = next(r['card_id'] for r in per_card if not r['error'] and
                        not any(row['instances'] for row in r['rows']))
    replay.setdefault(empty_sample, [])
    assert len({r['card_id'] for r in per_card}) == len(per_card)
    for result in per_card:
        if result['error']:
            continue
        for row in result['rows']:
            assert expected[result['card_id'], row['row']] == row['instances']
    conn = ro(out / 'inputs/cards.cdb')
    db_ids = {r[0] for r in conn.execute('SELECT id FROM datas')}
    conn.close()
    assert db_ids == {r['card_id'] for r in per_card}
    raw_ids = [r['card_id'] for r in read_lines(out / 'raw-text.jsonl.gz')]
    assert len(raw_ids) == len(db_ids) and set(raw_ids) == db_ids
    contract = list(csv.DictReader((out / 'atom-contract.csv').open(encoding='utf-8', newline='')))
    for row in contract:
        t = row['type']
        assert int(row['text_instances']) == counts[t, 'all']
        for name in ['positive', 'zero', 'negative']:
            assert int(row[name + '_instances']) == counts[t, name]
        assert sum(counts[t, n] for n in ['positive', 'zero', 'negative']) == counts[t, 'all']
        assert row['grade'] == '' and row['lua_confirmed_cards'] == ''
    code_types = set(json.loads((out / 'code-types.json').read_text(encoding='utf-8')))
    historic = {r['type'] for r in csv.DictReader((out / 'historical-types.csv').open(encoding='utf-8'))
                if r['source_file'] == 'pool_dump.txt'}
    assert {r['type'] for r in contract} == observed | code_types | historic
    refs = {r['ref_id']: r for r in csv.DictReader((out / 'code-refs.csv').open(encoding='utf-8'))}
    for row in csv.DictReader((out / 'fields.csv').open(encoding='utf-8', newline='')):
        expected_n = counts[row['type'], 'all']
        assert int(row['observations']) == expected_n
        for rid in json.loads(row['typed_consumer_refs']):
            assert rid in refs
            if row['field'] == 'declaration_payload':
                assert refs[rid]['role'] == 'typed_helper_read'
    raw = list(csv.DictReader((out / 'destroy-raw-differences.csv').open(encoding='utf-8')))
    ctr = collections.Counter(r['side'] for r in raw)
    assert ctr['both'] + ctr['text_only_raw'] == sum(r['text_present'] == 'True' for r in raw)
    assert ctr['both'] + ctr['lua_only_raw'] == sum(r['raw_api_present'] == 'True' for r in raw)
    # Verify that no live production file has acquired audit-induced changes.
    live_changed = []
    for row in csv.DictReader((out / 'frozen-files.csv').open(encoding='utf-8', newline='')):
        path = row['path']
        if path.startswith('scorer/') or path in ['cards.cdb', 'strings.conf']:
            if sha(root / path) != row['sha256']:
                live_changed.append(path)
    assert not live_changed, live_changed
    from .text import init_worker, parse_one
    init_worker(out / 'inputs')
    replay_errors = []
    for cid, atoms in sorted(replay.items()):
        result = parse_one(cid)
        if result['error'] or result['atoms'] != atoms:
            replay_errors.append(cid)
    assert not replay_errors, replay_errors
    text = json.loads((out / 'text-summary.json').read_text(encoding='utf-8'))
    assert text['instances'] == len(seen) and dict(rows) == text['rows']
    assert text['parsed_cards'] + text['error_cards'] == len(db_ids)
    scanners = []
    for source in sorted((root / 'tools/atom_contract').glob('*.py')):
        assert len(source.read_text(encoding='utf-8').splitlines()) <= 200, source
        dest = out / 'scanner/tools/atom_contract' / source.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        scanners.append({'path': str(source.relative_to(root)), 'sha256': sha(source)})
    checks = {'mechanical_checks': 'passed', 'acceptance': 'not_accepted',
              'scanned_card_ids': len(db_ids), 'instances': len(seen), 'rows': dict(rows),
              'sample_replayed_card_ids': sorted(replay), 'full_pool_replay': 'not_executed',
              'production_files_changed_since_freeze': live_changed,
              'blockers': ['Lua semantic/field reconciliation unresolved',
                           'Indirect scoring-consumer chains incomplete',
                           'C rulings pending evidence', 'Full-pool deterministic replay not executed']}
    write_json(out / 'verification.json', checks)
    manifest = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    with (out / 'dirty-files.csv').open(encoding='utf-8', newline='') as f:
        dirty_rows = list(csv.DictReader(f))
    manifest['dirty_provenance'] = {
        'audit_tool_files_at_freeze': sum(r['path'].startswith('tools/atom_contract/') for r in dirty_rows),
        'other_dirty_files_at_freeze': sum(not r['path'].startswith('tools/atom_contract/') for r in dirty_rows)}
    original_sources = [{'path': p.relative_to(out).as_posix(), 'sha256': sha(p)}
                        for p in sorted((out / 'scanner/text-original').rglob('*.py'))]
    manifest.update(status='draft_text_scanned_lua_inventory_only', scanner_sources=scanners,
                    text_scan_sources=original_sources,
                    scanner_capture='Exact text-scan modules recovered and matched to initial dirty-file SHA256; final audit tools separately archived.',
                    text_scan_command='python -m tools.atom_contract text --out ' + out.as_posix() + ' --workers 16',
                    interrupted_pilot={'workers': 4, 'completed_cards': 1000, 'seconds': 160.8,
                                       'status': 'interrupted_and_restarted_not_a_baseline'},
                    text_summary='text-summary.json', verification='verification.json',
                    errors=text['error_cards'], commands=[
                        'python -m tools.atom_contract ' + stage + ' --out ' + out.as_posix()
                        for stage in ['refs', 'lua', 'history', 'report', 'verify']])
    manifest['artifacts'] = {p.name: {'sha256': sha(p), 'bytes': p.stat().st_size}
                             for p in sorted(out.iterdir()) if p.is_file() and p.name != 'manifest.json'}
    write_json(out / 'manifest.json', manifest)
    shutil.copyfile(out / 'manifest.json', root / 'docs/tasks/atom-contract-v2/manifest.json')
    return checks
