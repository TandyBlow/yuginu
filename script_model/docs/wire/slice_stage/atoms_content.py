# -*- coding: utf-8 -*-
"""atoms_content — v8 原子记录的 API/位置核验（artifact 自述的族规则）。

`export_v8/coverage.json` 为每个原子族写明对应的引擎 API（如 DESTROY→`Duel.Destroy`、
SEARCH/SEND_TO_HAND→`Duel.SendtoHand`）。本片逐原子核：
- `site` 是源码里的真实调用；
- 该调用的方法属于族规则声明的 API；
- 原子 `span` == 调用所在语句起始行；`script_sha256` == 自算脚本 sha。

SEARCH 与 SEND_TO_HAND 共用 `Duel.SendtoHand`，其区分依赖组实参的来源数据流，本片不判。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import zipfile

from . import correspondence_map

_API = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\.([A-Za-z_][A-Za-z0-9_]*)')


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def family_methods(coverage_path):
    data = json.loads(pathlib.Path(coverage_path).read_text(encoding='utf-8'))
    out = {}
    for name, family in (data.get('families') or {}).items():
        methods = set()
        for rule in family.get('rules') or []:
            methods.update(_API.findall(rule))
        out[name] = sorted(methods)
    return out


def _check(atom, call, sha, families, totals):
    methods = families.get(atom.get('atom_type'))
    if not methods:
        totals['C26_family_unknown'] += 1
        return False
    if call is None:
        totals['C26_site_not_call'] += 1
        return False
    if call.get('shape') != 'field_call' or call.get('receiver') != 'Duel' \
            or call.get('method') not in methods:
        totals['C26_api'] += 1
        return False
    if call.get('lambda_depth'):
        totals['span_unjudged'] += 1
    elif atom.get('span') != call.get('stmt_line'):
        totals['C26_span'] += 1
        return False
    if atom.get('script_sha256') != sha:
        totals['C26_sha'] += 1
        return False
    totals['atoms_proven'] += 1
    return True


def run(zip_path, atoms_path, coverage_path, out_dir, limit=None,
        progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    families = family_methods(coverage_path)
    by_path = collections.defaultdict(list)
    with open(atoms_path, encoding='utf-8') as stream:
        for line in stream:
            if not line.strip():
                continue
            atom = json.loads(line)
            by_path[atom['path']].append(atom)
    totals = collections.Counter({'atoms': sum(len(v) for v in by_path.values())})
    samples = []
    paths = sorted(by_path)
    if limit is not None:
        paths = paths[:limit]
    for index, path in enumerate(paths):
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            continue
        sha = hashlib.sha256(raw).hexdigest()
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        for atom in by_path[path]:
            if not _check(atom, by_ptr.get(atom.get('site')), sha,
                          families, totals):
                if len(samples) < 50:
                    samples.append({'path': path, 'site': atom.get('site'),
                                    'atom_type': atom.get('atom_type')})
        if progress and (index + 1) % 2000 == 0:
            progress(f"scripts {index + 1}")
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'atoms': str(atoms_path),
                          'atoms_sha256': _file_sha(atoms_path),
                          'coverage': str(coverage_path),
                          'coverage_sha256': _file_sha(coverage_path)},
               'families': families,
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='v8 原子 API/位置核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--atoms',
                        default='script_model/docs/wire/export_v8/atoms.jsonl')
    parser.add_argument('--coverage',
                        default='script_model/docs/wire/export_v8/'
                                'coverage.json')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.atoms, args.coverage, args.out, args.limit,
                  progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
