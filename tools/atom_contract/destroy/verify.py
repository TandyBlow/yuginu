"""Verify provenance and coverage without converting pending semantics to acceptance."""
import collections
import io
import json
import pathlib
import shutil
import unittest
from ..common import dumps, read_lines, ro, sha, write_json
from ..lua_evidence import name, walk
from ..snapshot import check_frozen
from .prepare import read_csv
from .reviews import ALL


def source_keys(script):
    keys = set()
    for fn, definition in script.get('functions', {}).items():
        for jp, n, span, ancestors in walk(definition.get('body', {})):
            if n.get('node') == 'Call':
                api = name(n.get('callee'))
                if api in ['Duel.Destroy', 'Duel.SendtoGrave', 'Duel.SendtoHand', 'Duel.Remove']:
                    keys.add((span, api, dumps(n.get('args', []))))
    return keys


def verify(base, out):
    root = pathlib.Path(__file__).resolve().parents[3]
    baseline = json.loads((out / 'baseline.json').read_text(encoding='utf-8'))
    assert sha(base / 'manifest.json') == baseline['baseline_manifest_sha256']
    original = json.loads((base / 'manifest.json').read_text(encoding='utf-8'))
    for filename, value in original['artifacts'].items():
        assert sha(base / filename) == value['sha256'], filename
    check_frozen(base)
    changed = [r['path'] for r in read_csv(base / 'frozen-files.csv')
               if (r['path'].startswith('scorer/') or r['path'] in ['cards.cdb', 'strings.conf'])
               and sha(root / r['path']) != r['sha256']]
    assert not changed, changed
    cases = read_csv(out / 'differences.csv')
    original_cases = {r['card_id']: r for r in read_csv(base / 'destroy-raw-differences.csv')}
    assert len(cases) == len({r['card_id'] for r in cases}) == 3375
    assert {r['card_id'] for r in cases} == set(original_cases)
    for row in cases:
        assert row['raw_cohort'] == original_cases[row['card_id']]['side']
        assert row['grade'] == '' and row['whole_effect_equivalent'] == ''
    cohorts = collections.Counter(r['raw_cohort'] for r in cases)
    assert cohorts == {'text_only_raw': 720, 'lua_only_raw': 676, 'both': 1979}
    assert sum(r['primary_reason'] == 'pool_missing_script' for r in cases) == 124
    assert sum(r['raw_cohort'] == 'text_only_raw' and r['primary_reason'] != 'pool_missing_script' for r in cases) == 596
    cards = {r['card_id']: r for r in read_lines(out / 'cards.jsonl.gz')}
    traces = {r['card_id']: r for r in read_lines(out / 'text-traces-resolved.jsonl.gz')}
    assert set(traces) == set(cards) and len(cards) == 3375
    for cid, trace in traces.items():
        assert trace['hash_matches'] and not trace['error']
        assert trace['actual'] == trace['expected'] == cards[cid]['instance_sha256']
    fields = read_csv(out / 'destroy-field-audit.csv')
    coverage = collections.defaultdict(set)
    for row in fields:
        assert row['whole_effect_equivalent'] == ''
        coverage[row['card_id']].add(row['field'])
    required = {'target_owner', 'quantity', 'scopes_groups', 'is_targeting', 'effect_row', 'is_self',
                'effect_ownership', 'event_frequency'}
    assert set(coverage) == set(original_cases)
    assert all(v == required for v in coverage.values())
    assert {r['card_id'] for r in fields if r['status'] == 'unavailable_script_input'} == {
        r['card_id'] for r in cases if r['primary_reason'] == 'pool_missing_script'}
    summary = json.loads((out / 'destroy-summary.json').read_text(encoding='utf-8'))
    assert len(fields) == summary['field_audit_rows']
    assert dict(collections.Counter(r['status'] for r in fields)) == summary['field_statuses']
    conn = ro(base / 'inputs/script_model/_out/v2.sqlite3')
    library_keys = {}
    for path, payload in conn.execute("SELECT path,json FROM v2_script WHERE kind='lib'"):
        library_keys[path] = source_keys(json.loads(payload))
    conn.close()
    native_calls_checked = 0
    for record in read_lines(out / 'card-evidence.jsonl.gz'):
        cid = record['card_id']
        local_keys = source_keys(cards[cid]['script']) if cards[cid]['script'] else set()
        for fact in record['lua_facts']:
            if fact['mode'] != 'call':
                continue
            available = library_keys.get(fact['source_path'], local_keys)
            assert (fact['span'], fact['api'], dumps(fact['args'])) in available, fact
            native_calls_checked += 1
    assert {int(r['card_id']) for r in read_csv(out / 'manual-reviews.csv')} == ALL
    assert len(read_csv(out / 'pair-reviews.csv')) == 13
    implicit = read_csv(out / 'implicit-zone-instances.csv')
    assert len(implicit) == len({(r['card_id'], r['row'], r['ordinal']) for r in implicit}) == 1852
    assert collections.Counter(r['contract_id'] for r in implicit) == {
        'IMPLICIT_ZONE_OPERATION/DECLARATION_ZONE': 1796,
        'IMPLICIT_ZONE_OPERATION/EFFECT_OPPONENT_CHOICE': 56}
    test_stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromNames([
        'tools.atom_contract.test_audit', 'tools.atom_contract.destroy.test_destroy'])
    result = unittest.TextTestRunner(stream=test_stream).run(suite)
    assert result.wasSuccessful(), test_stream.getvalue()
    (out / 'tests.txt').write_text(test_stream.getvalue(), encoding='utf-8')
    determinism = out / 'determinism.json'
    stable = json.loads(determinism.read_text(encoding='utf-8')) if determinism.exists() else {'status': 'not_run'}
    if stable['status'] == 'passed':
        assert all(sha(out / n) == h for n, h in stable['artifact_sha256'].items())
    checks = {'status': 'mechanical_checks_passed_semantic_acceptance_pending',
              'baseline_36_artifact_hashes': 'passed', 'baseline_frozen_inputs': 'passed',
              'production_changes': changed, 'cohorts': dict(cohorts), 'text_replay_matches': len(traces),
              'field_coverage_cards': len(coverage), 'field_rows': len(fields),
              'native_source_route_facts_rechecked': native_calls_checked,
              'tests_run': result.testsRun, 'tests_passed': True,
              'repeated_audit_artifacts': stable['status'], 'implicit_split_instances': len(implicit),
              'whole_effect_equivalent_cards': None, 'overall_acceptance': 'not_accepted',
              'open_scope': ['Field binding and nested predicates for both-present cards',
                             '116 Lua operation/text correspondences and non-operation/mixed paths',
                             '1340142 text/script disagreement and 33407125 shared hook',
                             'Helper parameters, generated effect instantiation and early-return semantics']}
    write_json(out / 'verification.json', checks)
    from .render import render
    render(base, out)
    sources = []
    for path in sorted((root / 'tools/atom_contract').rglob('*.py')):
        if '__pycache__' in path.parts:
            continue
        assert len(path.read_text(encoding='utf-8').splitlines()) <= 200, path
        rel = path.relative_to(root)
        dest = out / 'scanner' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        sources.append({'path': rel.as_posix(), 'sha256': sha(path)})
    manifest = {'status': 'DESTROY_semantic_evidence_draft_not_accepted',
                'baseline_dir': str(base), 'baseline_manifest_sha256': baseline['baseline_manifest_sha256'],
                'run_dir': str(out), 'python_sources': sources,
                'scope': '3375 DESTROY raw-cohort cards and two IMPLICIT_ZONE_OPERATION contracts',
                'text_context_method': 'observational wrappers + exact frozen-instance SHA256 replay; no parser file mutation',
                'Lua_method': 'source graph/catalog only, no production interpreter extension or assumed execution',
                'commands': ['python -m tools.atom_contract.destroy ' + stage + ' --base ' + base.as_posix() +
                             ' --out ' + out.as_posix() for stage in ['prepare', 'trace', 'trace-extra', 'audit', 'implicit', 'verify']],
                'artifacts': {p.name: {'sha256': sha(p), 'bytes': p.stat().st_size}
                              for p in sorted(out.iterdir()) if p.is_file() and p.name != 'manifest.json'}}
    write_json(out / 'manifest.json', manifest)
    public = root / 'docs/tasks/atom-contract-v2'
    for source, target in [('report.md', 'destroy-report.md'), ('differences.csv', 'destroy-differences.csv'),
                           ('destroy-field-audit.csv', 'destroy-fields.csv'), ('pair-reviews.csv', 'destroy-pair-reviews.csv'),
                           ('implicit-zone-contracts.csv', 'implicit-zone-contracts.csv'), ('manifest.json', 'destroy-manifest.json')]:
        shutil.copyfile(out / source, public / target)
    return checks
