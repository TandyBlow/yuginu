"""Register historical dumps separately and reproduce the old name join."""
import collections
import csv
import datetime
import json
import re
import shutil
from .common import csv_out, dumps, sha, write_json


def effect_types(line):
    if not re.match(r'^  E\d+', line) or '| M:' not in line:
        return [], []
    left, meta = line.split('| M:', 1)
    action = left.split('| A:', 1)[1] if '| A:' in left else ''
    pattern = r'\(([A-Z][A-Z_0-9]*)(?=[ )])'
    return re.findall(pattern, action), re.findall(pattern, meta)


def inventory(root, out):
    manifests = list(csv.DictReader((out / 'frozen-files.csv').open(encoding='utf-8', newline='')))
    tracked = {r['path'] for r in manifests}
    files = ['_pool_dump.txt', '_pool_dump_hpc.txt', 'pool_dump.txt']
    for name in files:
        rel = 'historical/' + name
        dest = out / 'inputs' / rel
        if rel not in tracked:
            dest.parent.mkdir(exist_ok=True)
            digest = sha(root / name)
            shutil.copyfile(root / name, dest)
            if sha(dest) != digest or sha(root / name) != digest:
                raise RuntimeError('Historical input changed during registration')
            manifests.append({'path': rel, 'sha256': digest, 'bytes': dest.stat().st_size})
    csv_out(out / 'frozen-files.csv', manifests, ['path', 'sha256', 'bytes'])
    alignment = {r['card_id']: r for r in csv.DictReader(
        (out / 'card-alignment.csv').open(encoding='utf-8', newline=''))}
    evidence = list(csv.DictReader((out / 'destroy-evidence.csv').open(encoding='utf-8', newline='')))
    lua_names = {alignment.get(r['card_id'], {}).get('name', '') for r in evidence if r['card_id']}
    lua_names.discard('')
    summaries, name_diffs, type_rows = [], [], []
    for file in files:
        dump = (out / 'inputs/historical' / file).read_text(encoding='utf-8')
        counts, names = collections.defaultdict(collections.Counter), set()
        current, cards = '', 0
        for line in dump.splitlines():
            if line.startswith('=== ') and line.endswith(' ==='):
                current = line[4:-4]
                cards += 1
            action, meta = effect_types(line)
            for kind, value in [('action', action), ('meta', meta)]:
                ts = value
                counts[kind].update(ts)
                if kind == 'action' and 'DESTROY' in ts:
                    names.add(current)
        summary = {'file': file, 'sha256': sha(out / 'inputs/historical' / file),
                   'header': dump.splitlines()[0], 'card_blocks': cards, 'join_key': 'name',
                   'scope': 'ROW_MAIN_only_no_card_ID_in_header',
                   'text_destroy_names': len(names), 'lua_destroy_names': len(lua_names),
                   'both': len(names & lua_names), 'text_only': len(names - lua_names),
                   'lua_only': len(lua_names - names),
                   'counts': {k: {'types': len(v), 'instances': sum(v.values())} for k, v in counts.items()}}
        summaries.append(summary)
        for nm in sorted(names | lua_names):
            name_diffs.append({'source_file': file, 'card_name': nm,
                               'side': 'both' if nm in names & lua_names else
                                       'text_only' if nm in names else 'lua_only'})
        for kind, ctr in sorted(counts.items()):
            for t, n in sorted(ctr.items()):
                type_rows.append({'source_file': file, 'type': t, 'kind': kind, 'instances': n})
    csv_out(out / 'historical-types.csv', type_rows, ['source_file', 'type', 'kind', 'instances'])
    csv_out(out / 'historical-destroy-name-join.csv', name_diffs, ['source_file', 'card_name', 'side'])
    result = {'status': 'historical_reference_not_official_current_baseline', 'sources': summaries}
    write_json(out / 'historical-summary.json', result)
    manifest = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    manifest['supplemental_history_registered_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    manifest['historical_summary'] = 'historical-summary.json'
    write_json(out / 'manifest.json', manifest)
    return result
