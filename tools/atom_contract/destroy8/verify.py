"""Immutable input checks, full repeated derivations and scoped acceptance ledger for round eight."""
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
from ..destroy2.closed_set import archive_sources, assert_scanner_matches_previous_manifest, derive, group_mismatches, load_frozen_ownership, write_residual
from ..snapshot import check_frozen
from ..destroy2.native import DLL_SHA
from .render import render

STABLE = ['assembly.jsonl.gz', 'native-results.json', 'main-cause-resolutions.json',
    'effect-evidence.jsonl.gz', 'review116-dossiers.jsonl.gz', 'review116.csv', 'routes.csv',
    'bindings.csv', 'field-proofs.csv', 'differences.csv', 'scope-ledger.csv', 'summary.json',
    'implicit-lua-instances.csv', 'implicit-lua-selectors.csv', 'implicit-lua-reviews.csv',
    'implicit-lua-contracts.csv', 'implicit-lua-summary.json', 'experiments/c1340142-explicit-destroy.lua']


def read_csv(path):
    return list(csv.DictReader(path.open(encoding='utf-8', newline='')))


def check_manifest(source, expected):
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    assert len(manifest['artifacts']) == expected, (source, len(manifest['artifacts']))
    for filename, info in manifest['artifacts'].items():
        assert sha(source / filename) == info['sha256'], (source, filename)
    return {'run': str(source), 'manifest_sha256': sha(source / 'manifest.json'),
            'artifact_hashes_checked': expected}


def verify(base, prior, out):
    root = pathlib.Path(__file__).resolve().parents[3]
    assert sha(base / 'manifest.json') == '3a691e6469e1808eab16915d7320f882830e70c9e870e2fb002201e3557a9732'
    inputs = [check_manifest(source, expected) for source, expected in
              [(base, 36), (prior, 27), (prior.with_name('20261022-destroy-02'), 24),
               (prior.with_name('20261022-destroy-03'), 24), (prior.with_name('20261022-destroy-04'), 24),
               (prior.with_name('20261022-destroy-05'), 25),
               (prior.with_name('20261022-destroy-06'), 25),
               (prior.with_name('20261022-destroy-07'), 25)]]
    check_frozen(base)
    changed = [r['path'] for r in read_csv(base / 'frozen-files.csv')
               if (r['path'].startswith('scorer/') or r['path'] in ['cards.cdb', 'strings.conf'])
               and sha(root / r['path']) != r['sha256']]
    assert not changed, changed
    assert sha(out / 'inputs/ocgcore.dll') == DLL_SHA
    # 本轮冻结表：归档 scanner 优先（活表后续轮次增长不影响旧轮复验）
    OWNERSHIP_ROUTES, OWNERSHIP_ROUTE_META, SKIPPED = load_frozen_ownership(out)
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
    # 期望值按本轮定稿字面量钉死，与后续轮次增长的活表解耦：destroy-08 = 206 路由 / 121 卡
    expected_cards = { '10266279', '10669138', '10875327', '11232355', '12289247', '12670770', '13331639', '14553285',
         '14756848', '14934922', '15308295', '1580833', '16313112', '17151328', '17473466', '1764972',
         '17760003', '18621798', '18634367', '18897163', '19025379', '1953925', '19688343', '20281581',
         '2196767', '22011689', '22866836', '23213239', '24070330', '24487411', '24878656', '25072579',
         '2526224', '2572890', '25857977', '27015862', '27782503', '28265983', '28373620', '28423537',
         '31241087', '32442017', '33212663', '33280639', '33900648', '34379489', '34481518', '3493058',
         '35699', '3611830', '37115575', '3743515', '37491810', '37818794', '38459905', '39853199',
         '40139997', '40634253', '42427230', '42776855', '44052074', '44822037', '45533023', '47363932',
         '47766694', '48461764', '48736598', '49181828', '49407319', '51028231', '51497409', '51782995',
         '52711246', '55749927', '56322832', '57624336', '57793869', '58132856', '58153103', '5861892',
         '58672736', '59712426', '5973663', '61374414', '61465001', '61529473', '64182380', '64398890',
         '64867422', '66518509', '67159705', '6728559', '67745632', '69529567', '70117791', '70569684',
         '70771599', '71801447', '73193552', '75180828', '75775867', '76794549', '76895648', '7852509',
         '78744660', '78783557', '82466274', '8540986', '87468732', '88176533', '89477759', '89544521',
         '89824842', '90397998', '92359409', '92487128', '93130021', '95519486', '97417863', '98462037',
         '9888196',
    }
    assert len(owned) == 206
    assert {b['card_id'] for b in owned} == expected_cards
    assert all(b['binding_status'] == 'local_correspondence' for b in owned)
    # 表↔账本双射 + META 逐条对照：span/function/json_path 三元组任一不符即失败，
    # 交换同 span 两条 fact 的绑定（如 19688343 .0/.1）会因 json_path 错位在此暴露
    ledger_meta = {}
    for b in bindings:
        if b['schedule'] == 'operation_call_path':
            parts = b['source_ref'].split('::')[1].split(':', 2)
            ledger_meta[(int(b['card_id']), b['fact_id'])] = (int(parts[1]), parts[0], parts[2])
    bound_keys = {(int(r['card_id']), r['fact_id']) for r in owned}
    # 路由级表 ⊆ 绑定（差集即卡级表 OWNERSHIP 的绑定，各卡恰一条 op 路由无交换面）
    assert OWNERSHIP_ROUTES.keys() <= bound_keys, (OWNERSHIP_ROUTES.keys() - bound_keys)
    # 组值断言：META 只锁 fact→AST 路径，fact→文本组须逐键比对——交换同 span 绑定的组值在此拦下
    bound_by_key = {(int(r['card_id']), r['fact_id']): r for r in owned}
    assert not group_mismatches(bound_by_key, OWNERSHIP_ROUTES)
    for key in OWNERSHIP_ROUTES:
        assert ledger_meta[key] == OWNERSHIP_ROUTE_META[key], (key, ledger_meta[key], OWNERSHIP_ROUTE_META[key])
    assert not expected_cards & {str(cid) for cid in SKIPPED}
    # 封闭集完备性：population = bound ∪ skipped ∪ residual；同形（恰 2 路由×恰 2 组）残余定稿 0 张（同形批收官）
    derivation = derive(out / 'bindings.csv', out / 'differences.csv', skipped=SKIPPED)
    pop_keys = {(r['card_id'], r['fact_id']) for r in derivation['population']}
    covered = bound_keys | {(int(r['card_id']), r['fact_id']) for r in derivation['skipped']} \
        | {(r['card_id'], r['fact_id']) for r in derivation['residual']}
    assert covered == pop_keys, len(covered ^ pop_keys)
    resid_by_card = collections.defaultdict(list)
    for r in derivation['residual']:
        resid_by_card[r['card_id']].append(r)
    same_shape = {c for c, rs in resid_by_card.items()
                  if len(rs) == 2 and all(len(json.loads(r['candidate_groups'])) == 2 for r in rs)}
    assert len(same_shape) == 0, len(same_shape)
    assert write_residual(out / 'ownership-residual.csv', derivation) == len(derivation['residual'])
    by_field = collections.defaultdict(set)
    for field in fields:
        by_field[field['fact_id']].add(field['field'])
        assert not field['whole_effect_equivalent']
    required = {'target_owner', 'quantity', 'scopes_groups', 'is_targeting', 'effect_row', 'is_self', 'effect_ownership', 'event_frequency'}
    assert all(v == required for v in by_field.values())
    assert set(by_field) == {b['fact_id'] for b in bindings if b['binding_status'] != 'unresolved'}
    # 判据只取 Lua 侧（target 回调内动态设卡/SelectTarget 而注册未观察）；legacy 文本原子只是对照栏
    dynamic_fields = sum(1 for r in fields if r['field'] == 'is_targeting' and r['status'] == 'dynamic_property_unobserved')
    assert len(read_csv(out / 'review116.csv')) == 116
    repeated = {name: {'sha256': sha(out / name), 'repeat_sha256': sha(out / 'repeat' / name)} for name in STABLE}
    assert all(v['sha256'] == v['repeat_sha256'] for v in repeated.values())
    write_json(out / 'determinism.json', {'status': 'passed', 'artifacts_compared': len(repeated), 'artifacts': repeated})
    test_stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromNames(['tools.atom_contract.test_audit',
        'tools.atom_contract.destroy.test_destroy', 'tools.atom_contract.destroy2.test_destroy2',
        'tools.atom_contract.destroy3.test_destroy3', 'tools.atom_contract.destroy4.test_destroy4',
        'tools.atom_contract.destroy5.test_destroy5', 'tools.atom_contract.destroy6.test_destroy6',
        'tools.atom_contract.destroy7.test_destroy7', 'tools.atom_contract.destroy8.test_destroy8'])
    result = unittest.TextTestRunner(stream=test_stream).run(suite)
    assert result.wasSuccessful(), test_stream.getvalue()
    (out / 'tests.txt').write_text(test_stream.getvalue(), encoding='utf-8')
    summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    checks = {'status': 'mechanical_checks_passed_semantic_acceptance_pending',
        'baseline_artifacts_checked': [36, 27, 24, 24, 24, 25, 25, 25], 'production_changes': changed,
        'cards': len(cases), 'original_Lua_initializations': len(assembly), 'initialization_errors': 0,
        'ownership_routes_bound': len(owned), 'ownership_cards_covered': len(expected_cards),
        'ownership_reviews_skipped': 13,  # 本轮定稿值（活表后继轮次会增长，重跑不得改写已复核产物）
        'same_shape_residual_cards': len(same_shape), 'meta_triples_checked': len(OWNERSHIP_ROUTES),
        'group_values_checked': len(OWNERSHIP_ROUTES),
        'both_cards_with_local_anchors': summary['both_cards_with_local_anchors'],
        'dynamic_property_unobserved_fields': dynamic_fields,
        'tests_run': result.testsRun, 'tests_passed': True, 'native_scenarios': 6,
        'repeated_artifacts': len(repeated), 'two_main_cause_status': 'resolved',
        'review116_scope': 'source_routine_and_clause_not_full_contract',
        'DESTROY_closed': False, 'overall_acceptance': 'not_accepted', 'C_final_decisions': 0}
    write_json(out / 'verification.json', checks)
    render(base, prior, out)
    audit_files = list((root / 'tools/atom_contract').rglob('*.py')) + list((root / 'tools/atom_contract/destroy2').glob('*.lua'))
    runtime_files = {pathlib.Path(m.__file__).resolve() for key, m in sys.modules.copy().items()
                     if key.startswith('script_model.') and getattr(m, '__file__', None)}
    runtime_files.add(root / 'script_model/engine/observer.lua')
    for path in sorted(set(audit_files) | runtime_files):
        if path.suffix == '.py' and path in audit_files:
            assert len(path.read_text(encoding='utf-8').splitlines()) <= 200, path
    # 归档保留守卫：既有 scanner 文件不覆盖（复验不得写回活表），新文件才落盘
    sources = archive_sources(out, [(p.relative_to(root).as_posix(), p) for p in sorted(set(audit_files) | runtime_files)])
    assert_scanner_matches_previous_manifest(out, sources)
    manifest = {'status': 'DESTROY_round8_draft_not_accepted', 'immutable_inputs': inputs,
        'run_dir': str(out), 'runtime_and_audit_sources': sources,
        'commands': ['python -m tools.atom_contract.destroy8 ' + stage + ' --base ' + base.as_posix() +
                     ' --prior ' + prior.as_posix() + ' --out ' + out.as_posix()
                     for stage in ['native', 'assembly', 'audit', 'implicit', 'verify']],
        'repeat_method': 'native/assembly/audit/implicit stages repeated with --out run_dir/repeat; identical DLL copy; see determinism.json',
        'scope': 'Round-two ledgers plus card-level and fact-level manual ownership bindings (35 + 171 routes) and 13 recorded skips',
        'semantic_limit': 'No whole-effect equivalence or final C decision; no production migration',
        'artifacts': {p.relative_to(out).as_posix(): {'sha256': sha(p), 'bytes': p.stat().st_size}
            for p in sorted(out.rglob('*')) if p.is_file() and p.name != 'manifest.json'
            and not any(part in ['repeat', 'scanner', '__pycache__'] for part in p.relative_to(out).parts)}}
    write_json(out / 'manifest.json', manifest)
    for source, target in [('report.md', 'destroy-round8-report.md'), ('differences.csv', 'destroy-round8-differences.csv'),
                           ('bindings.csv', 'destroy-round8-bindings.csv'), ('manifest.json', 'destroy-round8-manifest.json'),
                           ('ownership-residual.csv', 'destroy-ownership-residual.csv')]:
        shutil.copyfile(out / source, root / 'docs/tasks/atom-contract-v2' / target)
    return checks
