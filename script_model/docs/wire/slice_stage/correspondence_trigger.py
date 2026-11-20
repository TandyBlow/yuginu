# -*- coding: utf-8 -*-
"""correspondence_trigger — 全池 O-TRIGGER 码槽核验（code + effect_type）。

`code_slot {effect_type, code, code_class, assembly_ctx}`：
- `code` 必须等于 `SetCode(...)` 的源码实参（常量名或数字）；
- `effect_type` 必须等于同一接收者在同一函数里的某个 `SetType(...)` 实参文本
  （精确或去空格后相等）；
- `code_class` 与 `assembly_ctx` 需要码册/装配语义，未判。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from . import correspondence_map

_MARKS = (b'"obligation": "O-TRIGGER"', b'"obligation":"O-TRIGGER"')


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _records(delivery_dir, path):
    target = pathlib.Path(delivery_dir) / 'records' / (
        path.split('/')[-1] + '.jsonl')
    if not target.exists():
        return []
    with target.open('rb') as stream:
        return [json.loads(raw.decode('utf-8')) for raw in stream
                if any(mark in raw for mark in _MARKS)]


def _check(record, call, calls, sha, totals):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'code_slot':
        totals['C16_representation'] += 1
        return
    if (record.get('evidence') or {}).get('source_sha256') != sha:
        totals['C16_sha_mismatch'] += 1
        return
    payload = reps[0].get('payload') or {}
    if call is None or call.get('method') != 'SetCode':
        totals['C16_call_shape'] += 1
        return
    if not call.get('args'):
        totals['C16_no_arg'] += 1
        return
    source = call['args'][0]
    code = payload.get('code')
    code_state = 'unjudged'
    if source['value_kind'] == 'const_ref':
        if code != source['literal']:
            totals['C16_code'] += 1
            totals['content_failed'] += 1
            return
        totals['code_proven'] += 1
        code_state = 'proven'
    elif source['value_kind'] == 'lit' and isinstance(source['literal'], int):
        if str(code) != str(source['literal']):
            totals['C16_code'] += 1
            totals['content_failed'] += 1
            return
        totals['code_proven'] += 1
        code_state = 'proven'
    else:
        totals['code_unjudged'] += 1
    texts = [other['args_texts'][0] for other in calls
             if other['function'] == call['function']
             and other.get('receiver') == call.get('receiver')
             and other.get('method') == 'SetType'
             and other.get('args_texts')]
    effect_type = payload.get('effect_type')
    if not texts:
        totals['type_unjudged'] += 1
        totals['content_unjudged'] += 1
        return
    if effect_type in texts or effect_type in [t.replace(' ', '')
                                               for t in texts]:
        totals['type_proven'] += 1
        totals['content_proven' if code_state == 'proven'
               else 'content_unjudged'] += 1
    else:
        totals['C16_effect_type'] += 1
        totals['content_failed'] += 1


def run(zip_path, ledger_path, delivery_dir, out_dir, limit=None,
        progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    paths = sorted(name for name in archive.namelist()
                   if name.endswith('.lua'))
    totals = collections.Counter()
    samples = []
    done = 0
    for path in paths:
        if limit is not None and done >= limit:
            break
        done += 1
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            continue
        sha = hashlib.sha256(raw).hexdigest()
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        totals['scripts'] += 1
        for record in _records(delivery_dir, path):
            ptr = (record.get('evidence') or {}).get('source_ptr')
            call = by_ptr.get(ptr)
            totals['records'] += 1
            before = sum(value for name, value in totals.items()
                         if name.startswith('C16_'))
            _check(record, call, mapped['calls'], sha, totals)
            after = sum(value for name, value in totals.items()
                        if name.startswith('C16_'))
            if after != before and len(samples) < 50:
                samples.append({'path': path, 'ptr': ptr})
        if progress and done % 2000 == 0:
            progress(f"scripts {done}")
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='O-TRIGGER 码槽核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.delivery, args.out, args.limit,
                  progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
