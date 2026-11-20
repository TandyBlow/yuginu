# -*- coding: utf-8 -*-
"""ledger_translated_atoms — 总账 `translated` 条目的完成记录可核验性。

总账把所有 `translated` 条目（20,161 条，全部是 O-ACTION）的完成记录指向
`v8_atoms` 工件。本片核：这些条目的 `representation.key` 能否在
`export_v8/atoms.jsonl` 里**逐字段**找到（path/site/atom_type/function/script_sha256），
以及工件/形态字段是否合法。反向只作观测：未被引用的 atom 数量。
"""
import argparse
import collections
import hashlib
import json
import pathlib

KEY_FIELDS = ('path', 'site', 'atom_type', 'function', 'script_sha256')


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _key(record):
    return tuple(record.get(name) for name in KEY_FIELDS)


def run(ledger_path, atoms_path, out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    atoms = collections.defaultdict(list)
    totals = collections.Counter()
    with open(atoms_path, encoding='utf-8') as stream:
        for line in stream:
            if not line.strip():
                continue
            record = json.loads(line)
            atoms[_key(record)].append(record)
            totals['atoms'] += 1
    referenced = set()
    examples = []
    for raw in open(ledger_path, 'rb'):
        if b'"translated"' not in raw:
            continue
        row = json.loads(raw.decode('utf-8'))
        for entry in row.get('translation') or []:
            if entry.get('status') != 'translated':
                continue
            totals['translated'] += 1
            rep = entry.get('representation') or {}
            if rep.get('kind') != 'atom' or rep.get('artifact') != 'v8_atoms':
                totals['C24_representation'] += 1
                continue
            keys = rep.get('key') or []
            if not keys or len(keys) > 2 or any(
                    not isinstance(item, dict) or
                    any(name not in item for name in KEY_FIELDS)
                    for item in keys):
                totals['C24_key_shape'] += 1
                continue
            if len(keys) > 1:
                totals['multi_key_entries'] += 1
            missing = False
            multiple = False
            for item in keys:
                key = _key(item)
                matches = atoms.get(key) or []
                if len(matches) == 1:
                    referenced.add(key)
                elif not matches:
                    missing = True
                else:
                    multiple = True
            if missing:
                totals['C24_atom_missing'] += 1
                if len(examples) < 20:
                    examples.append(entry.get('id'))
            elif multiple:
                totals['C24_atom_multiple'] += 1
            else:
                totals['translated_proven'] += 1
    totals['atoms_referenced'] = len(referenced)
    totals['atoms_unreferenced'] = totals['atoms'] - len(referenced)
    payload = {'inputs': {'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'atoms': str(atoms_path),
                          'atoms_sha256': _file_sha(atoms_path)},
               'totals': dict(sorted(totals.items())),
               'examples': examples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='translated 条目的 v8 原子核验')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--atoms',
                        default='script_model/docs/wire/export_v8/atoms.jsonl')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.ledger, args.atoms, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
