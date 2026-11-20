"""Immutable input checks, full repeated derivations and scoped acceptance ledger for round three."""
import collections
import csv
import io
import json
import pathlib
import platform
import shutil
import sys
import unittest
from ..common import read_lines, sha, write_json
from ..snapshot import check_frozen
from ..destroy2.native import DLL_SHA
from ..destroy2.ownership import OWNERSHIP, SKIPPED
from .render import render

STABLE = ['assembly.jsonl.gz', 'native-results.json', 'main-cause-resolutions.json',
    'effect-evidence.jsonl.gz', 'review116-dossiers.jsonl.gz', 'review116.csv', 'routes.csv',
    'bindings.csv', 'field-proofs.csv', 'differences.csv', 'scope-ledger.csv', 'summary.json',
    'implicit-lua-instances.csv', 'implicit-lua-selectors.csv', 'implicit-lua-reviews.csv',
    'implicit-lua-contracts.csv', 'implicit-lua-summary.json', 'experiments/c1340142-explicit-destroy.lua']


def read_csv(path):
    return list(csv.DictReader(path.open(encoding='utf-8', newline='')))


def verify(base, prior, out):
    root = pathlib.Path(__file__).resolve().parents[3]
    assert sha(base / 'manifest.json') == '3a691e6469e1808eab16915d7320f882830e70c9e870e2fb002201e3557a9732'
    inputs = []
    for source, expected in [(base, 36), (prior, 27)]:
        manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
        assert len(manifest['artifacts']) == expected
        for filename, info in manifest['artifacts'].items():
            assert sha(source / filename) == info['sha256'], (source, filename)
        inputs.append({'run': str(source), 'manifest_sha256': sha(source / 'manifest.json'),
                       'artifact_hashes_checked': expected})
    round2 = prior.with_name('20261022-destroy-02')
    round2_manifest = json.loads((round2 / 'manifest.json').read_text(encoding='utf-8'))
    assert round2_manifest['status'] == 'DESTROY_round2_draft_not_accepted'
    assert len(round2_manifest['artifacts']) == 24
    assert all(sha(round2 / name) == info['sha256'] for name, info in round2_manifest['artifacts'].items())
    inputs.append({'run': str(round2), 'manifest_sha256': sha(round2 / 'manifest.json'),
                   'artifact_hashes_checked': 24})
    check_frozen(base)
    changed = [r['path'] for r in read_csv(base / 'frozen-files.csv')
               if (r['path'].startswith('scorer/') or r['path'] in ['cards.cdb', 'strings.conf'])
               and sha(root / r['path']) != r['sha256']]
    assert not changed, changed
    assert sha(out / 'inputs/ocgcore.dll') == DLL_SHA
    write_json(out / 'baseline.json', {'immutable_inputs': inputs, 'native_dll_sha256': DLL_SHA,
        'production_changes': changed, 'python': platform.python_version()})
    before_resolution = sha(out / 'main-cause-resolutions.json')
    from ..destroy2.resolutions import emit as resolutions
    resolutions(base, out)
    assert sha(out / 'main-cause-resolutions.json') == before_resolution
    prior_cases = {r['card_id']: r for r in read_csv(prior / 'differences.csv')}
    cases = read_csv(out / 'differences.csv')
    assert len(cases) == len({r['card_id'] for r in cases}) == 3375
    assert {r['card_id'] for r in cases} == set(prior_cases)
    assert collections.Counter(r['raw_cohort'] for r in cases) == {'both': 1979, 'text_only_raw': 720, 'lua_only_raw': 676}
    assert all(not r['grade'] and not r['whole_effect_equivalent'] for r in cases)
    assembly = list(read_lines(out / 'assembly.jsonl.gz'))
    assert len(assembly) == len({r['card_id'] for r in assembly}) == 3251
    assert all(r['status'] == 'observed' and not r['operations_executed'] and not r['exception'] and not r['errors'] for r in assembly)
    bindings, fields = read_csv(out / 'bindings.csv'), read_csv(out / 'field-proofs.csv')
    owned = [b for b in bindings if b['binding_method'] == 'manual_ownership_correspondence']
    assert len(owned) == len(OWNERSHIP) == 35
    assert {b['card_id'] for b in owned} == {str(cid) for cid in OWNERSHIP}
    assert all(b['binding_status'] == 'local_correspondence' for b in owned)
    assert not {str(cid) for cid in OWNERSHIP} & {str(cid) for cid in SKIPPED}
    by_field = collections.defaultdict(set)
    for field in fields:
        by_field[field['fact_id']].add(field['field'])
        assert not field['whole_effect_equivalent']
    required = {'target_owner', 'quantity', 'scopes_groups', 'is_targeting', 'effect_row', 'is_self', 'effect_ownership', 'event_frequency'}
    assert all(v == required for v in by_field.values())
    assert set(by_field) == {b['fact_id'] for b in bindings if b['binding_status'] != 'unresolved'}
    assert len(read_csv(out / 'review116.csv')) == 116
    repeated = {name: {'sha256': sha(out / name), 'repeat_sha256': sha(out / 'repeat' / name)} for name in STABLE}
    assert all(v['sha256'] == v['repeat_sha256'] for v in repeated.values())
    write_json(out / 'determinism.json', {'status': 'passed', 'artifacts_compared': len(repeated), 'artifacts': repeated})
    test_stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromNames(['tools.atom_contract.test_audit',
        'tools.atom_contract.destroy.test_destroy', 'tools.atom_contract.destroy2.test_destroy2',
        'tools.atom_contract.destroy3.test_destroy3'])
    result = unittest.TextTestRunner(stream=test_stream).run(suite)
    assert result.wasSuccessful(), test_stream.getvalue()
    (out / 'tests.txt').write_text(test_stream.getvalue(), encoding='utf-8')
    summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    checks = {'status': 'mechanical_checks_passed_semantic_acceptance_pending',
        'baseline_artifacts_checked': [36, 27, 24], 'production_changes': changed,
        'cards': len(cases), 'original_Lua_initializations': len(assembly), 'initialization_errors': 0,
        'ownership_reviews_bound': len(owned), 'ownership_reviews_skipped': len(SKIPPED),
        'both_cards_with_local_anchors': summary['both_cards_with_local_anchors'],
        'tests_run': result.testsRun, 'tests_passed': True, 'native_scenarios': 6,
        'repeated_artifacts': len(repeated), 'two_main_cause_status': 'resolved',
        'review116_scope': 'source_routine_and_clause_not_full_contract',
        'DESTROY_closed': False, 'overall_acceptance': 'not_accepted', 'C_final_decisions': 0}
    write_json(out / 'verification.json', checks)
    render(base, prior, out)
    sources = []
    audit_files = list((root / 'tools/atom_contract').rglob('*.py')) + list((root / 'tools/atom_contract/destroy2').glob('*.lua'))
    runtime_files = {pathlib.Path(m.__file__).resolve() for key, m in sys.modules.copy().items()
                     if key.startswith('script_model.') and getattr(m, '__file__', None)}
    runtime_files.add(root / 'script_model/engine/observer.lua')
    for path in sorted(set(audit_files) | runtime_files):
        if path.suffix == '.py' and path in audit_files:
            assert len(path.read_text(encoding='utf-8').splitlines()) <= 200, path
        rel = path.relative_to(root)
        destination = out / 'scanner' / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
        sources.append({'path': rel.as_posix(), 'sha256': sha(path), 'archive': destination.relative_to(out).as_posix()})
    manifest = {'status': 'DESTROY_round3_draft_not_accepted', 'immutable_inputs': inputs,
        'run_dir': str(out), 'runtime_and_audit_sources': sources,
        'commands': ['python -m tools.atom_contract.destroy3 ' + stage + ' --base ' + base.as_posix() +
                     ' --prior ' + prior.as_posix() + ' --out ' + out.as_posix()
                     for stage in ['native', 'assembly', 'audit', 'implicit', 'verify']],
        'repeat_method': 'native/assembly/audit/implicit stages repeated with --out run_dir/repeat; identical DLL copy; see determinism.json',
        'scope': 'Round-two ledgers plus 35 manual route-to-clause ownership bindings and 7 recorded skips',
        'semantic_limit': 'No whole-effect equivalence or final C decision; no production migration',
        'artifacts': {p.relative_to(out).as_posix(): {'sha256': sha(p), 'bytes': p.stat().st_size}
            for p in sorted(out.rglob('*')) if p.is_file() and p.name != 'manifest.json'
            and not any(part in ['repeat', 'scanner', '__pycache__'] for part in p.relative_to(out).parts)}}
    write_json(out / 'manifest.json', manifest)
    for source, target in [('report.md', 'destroy-round3-report.md'), ('differences.csv', 'destroy-round3-differences.csv'),
                           ('bindings.csv', 'destroy-round3-bindings.csv'), ('manifest.json', 'destroy-round3-manifest.json')]:
        shutil.copyfile(out / source, root / 'docs/tasks/atom-contract-v2' / target)
    return checks
