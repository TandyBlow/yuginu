"""Two scoped main-cause resolutions with frozen source and native counterexamples."""
import hashlib
import json
import zipfile
from ..common import dumps, ro, write_json
from ..lua_evidence import name, walk


def events(case, label):
    return [e['args'] for e in case['result']['events'] if e['name'] == label]


def emit(base, out):
    experiments = json.loads((out / 'native-results.json').read_text(encoding='utf-8'))
    by_name = {r['case']['name']: r for r in experiments}
    assert all(not r['result']['errors'] for r in experiments)
    reference = by_name['negate_special_summon_original']
    control = by_name['negate_special_summon_explicit_destroy_control']
    assert events(reference, 'summon.eligible') == events(control, 'summon.eligible') == [[True, True, 3]]
    assert events(reference, 'summon.counters_after') == events(control, 'summon.counters_after') == [[0]]
    assert events(reference, 'summon.result') == [[16, 1024, False]]
    assert events(control, 'summon.result') == [[16, 65, True]]
    assert not events(reference, 'Duel.Destroy') and len(events(control, 'Duel.Destroy')) == 1
    assert len(events(by_name['labrynth_external_card_operation'], 'Duel.Destroy')) == 1
    positive = by_name['labrynth_external_card_operation']
    assert events(positive, 'marker.before') == [[True]] and events(positive, 'marker.after') == [[False]]
    assert any(c[0] == 33407125 for p, loc, cards in positive['result']['states'][-1][3]
               if p == 0 and loc == 8 for c in cards)
    for key in ['labrynth_no_marker', 'labrynth_decline']:
        assert not events(by_name[key], 'Duel.Destroy')
    db = ro(base / 'inputs/script_model/_out/v2.sqlite3')
    zip_file = zipfile.ZipFile(base / 'inputs/script.zip')
    ingress = []
    for path in zip_file.namelist():
        if path.endswith('.lua') and b'LabrynthDestroyOp' in zip_file.read(path) and path != 'script/utility.lua':
            payload = json.loads(db.execute('SELECT json FROM v2_script WHERE path=?', (path,)).fetchone()[0])
            for function, definition in payload['functions'].items():
                for jp, node, span, ancestors in walk(definition['body']):
                    if node.get('node') == 'Call' and name(node.get('callee')) in ['aux.LabrynthDestroyOp', 'Auxiliary.LabrynthDestroyOp']:
                        ingress.append({'path': path, 'sha256': payload['source']['sha256'], 'function': function,
                                        'json_path': jp, 'span': span, 'args': node['args']})
    assert {r['path'] for r in ingress} == {'script/c32785578.lua', 'script/c5380979.lua', 'script/c92714517.lua'}
    source = zip_file.read('script/c1340142.lua')
    assert b'Duel.Destroy' not in source
    source_docs = {path: json.loads(db.execute('SELECT json FROM v2_script WHERE path=?', (path,)).fetchone()[0])
                   for path in ['script/c1340142.lua', 'script/c33407125.lua', 'script/utility.lua']}
    for path, doc in source_docs.items():
        assert hashlib.sha256(zip_file.read(path)).hexdigest() == doc['source']['sha256']
    mutation = source.replace(b'Duel.NegateSummon(eg)', b'Duel.NegateSummon(eg)\n Duel.Destroy(eg,REASON_EFFECT)')
    (out / 'experiments').mkdir(exist_ok=True)
    (out / 'experiments/c1340142-explicit-destroy.lua').write_bytes(mutation)
    result = {'status': 'two_main_causes_resolved_whole_contracts_open', 'cases': [
        {'card_id': 1340142, 'text_row': 1, 'text_effect_id': 3, 'lua_effect_ref': '$.effects[2]',
         'source_function': 's.disop', 'source_spans': [72, 73, 74, 75],
         'source_sha256': source_docs['script/c1340142.lua']['source']['sha256'],
         'main_cause': 'frozen_script_negates_summon_without_effect_destruction',
         'reason': 'Original disop has NegateSummon and counter removal, no Destroy. Native inherent special summon ends with REASON_RULE, not REASON_DESTROY.',
         'evidence_grade': 'A', 'evidence_scope': 'original operation body and controlled native summon lifecycle',
         'counterexample': 'Explicit Destroy control changes reason 1024 to 65, while both eligibility checks pass and counters fall from 3 to 0.',
         'mutation_sha256': hashlib.sha256(mutation).hexdigest(),
         'limits': 'A fixture continuous EVENT_SPSUMMON callback invokes the original operation with its registered effect; this is not an exhaustive live activation/count-limit proof.',
         'decision': 'Do not restore the missing destruction clause from text; retain summon-negation facts and audit other fields separately.',
         'whole_effect_equivalent': None, 'C_final_decision': None},
        {'card_id': 33407125, 'text_row': 1, 'text_effect_id': 1, 'lua_effect_ref': '$.effects[1]',
         'main_cause': 'external_card_operations_call_shared_labrynth_helper',
         'ingress': ingress, 'helper': {'path': 'script/utility.lua', 'function': 'Auxiliary.LabrynthDestroyOp', 'span': [1096, 1113],
                                      'sha256': source_docs['script/utility.lua']['source']['sha256']},
         'marker_source_sha256': source_docs['script/c33407125.lua']['source']['sha256'],
         'evidence_grade': 'B', 'evidence_scope': 'cross-card operation ingress, marker lookup, helper target selector and Destroy',
         'dependency': 'Registered player effect code 33407125, FZONE range, count key 33407125; helper checks trap/set/status/type and choice before consuming count.',
         'selection': {'player': 'tp', 'own_location': 'LOCATION_ONFIELD', 'opponent_location': 'LOCATION_ONFIELD', 'min': 1, 'max': 1},
         'counterexample': 'Missing marker or declining choice suppresses Destroy in original card-operation fixtures.',
         'limits': 'Native fixture invokes the original external card operation directly, with own monster zone full. Normal activation eligibility, all other traps and later turns are not exhaustively simulated.',
         'decision': 'Replace card-local Destroy lookup with a cross-card helper dependency in the proposed contract; do not synthesize a card-local operation.',
         'whole_effect_equivalent': None, 'C_final_decision': None}]}
    write_json(out / 'main-cause-resolutions.json', result)
    db.close()
    zip_file.close()
    return result
