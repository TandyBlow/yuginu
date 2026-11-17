# -*- coding: utf-8 -*-
"""payload_key_audit — 交付 payload 的**必填键存在性**审计（只读）。

`verify_pool_delivery.py` 只查「键 ⊆ 合同键集」与值类型；合同的 `(opt)` 标记意味着
未标 `(opt)` 的键是必填。本片逐 representation 检查必填键缺失（含嵌套对象/数组），
补上这一机器侧缺口。不改合同、交付、生产代码。
"""
import argparse
import collections
import hashlib
import json
import pathlib


def _strip(text):
    """去掉类型串的括号注解与分号散文（保留字段级 (opt) 由调用方先判）。"""
    depth = 0
    for index, ch in enumerate(text):
        if ch == '(' and depth == 0:
            return text[:index].strip()
        if ch in '<{[':
            depth += 1
        elif ch in '>}]':
            depth -= 1
        elif ch in '；;' and depth == 0:
            return text[:index].strip()
    return text.strip()


def _split(body):
    pieces, depth, start = [], 0, 0
    for index, ch in enumerate(body):
        if ch in '<{(':
            depth += 1
        elif ch in '>})':
            depth -= 1
        elif ch == ',' and depth == 0:
            pieces.append(body[start:index])
            start = index + 1
    pieces.append(body[start:])
    return pieces


def parse(text):
    text = _strip(text or '')
    if not text:
        return None
    parts, depth, start = [], 0, 0
    for index, ch in enumerate(text):
        if ch in '<{(':
            depth += 1
        elif ch in '>})':
            depth -= 1
        elif ch == '|' and depth == 0:
            parts.append(text[start:index])
            start = index + 1
    if parts:
        parts.append(text[start:])
        return {'kind': 'union',
                'options': [parse(part) for part in parts if part.strip()]}
    if text.startswith('array<') and text.endswith('>'):
        return {'kind': 'array', 'item': parse(text[6:-1])}
    if text.startswith('{') and text.endswith('}'):
        fields = {}
        for piece in _split(text[1:-1]):
            if ':' not in piece:
                continue
            name, _, spec = piece.partition(':')
            fields[name.strip()] = {'ast': parse(spec),
                                    'optional': '(opt)' in spec}
        return {'kind': 'object', 'fields': fields}
    return {'kind': 'scalar'}


def missing(ast, value, path, out):
    if ast is None:
        return
    kind = ast['kind']
    if kind == 'union':
        if isinstance(value, dict):
            for option in ast['options']:
                if option and option['kind'] == 'object':
                    missing(option, value, path, out)
                    return
        return
    if kind == 'array':
        if isinstance(value, list):
            for index, item in enumerate(value):
                missing(ast['item'], item, f'{path}[{index}]', out)
        return
    if kind == 'object':
        if not isinstance(value, dict):
            return
        for name, field in ast['fields'].items():
            if name not in value:
                if not field['optional']:
                    out.append(f'{path}.{name}')
            else:
                missing(field['ast'], value[name], f'{path}.{name}', out)


def run(delivery_dir, contract_path, out_dir):
    contract = json.loads(pathlib.Path(contract_path).read_text(
        encoding='utf-8'))
    specs = dict(contract.get('payload_types') or {})
    parsed = {kind: parse(spec) for kind, spec in specs.items()}
    records = pathlib.Path(delivery_dir) / 'records'
    totals = collections.Counter()
    by_field = collections.Counter()
    samples = []
    digest = hashlib.sha256()
    for target in sorted(records.iterdir()):
        if target.suffix != '.jsonl':
            continue
        blob = target.read_bytes()
        digest.update(blob)
        for raw in blob.splitlines():
            record = json.loads(raw.decode('utf-8'))
            totals['records'] += 1
            for rep in record.get('representations') or []:
                kind = rep.get('kind')
                if kind not in parsed:
                    totals['unknown_kind'] += 1
                    continue
                totals['representations'] += 1
                errors = []
                missing(parsed[kind], rep.get('payload') or {}, kind, errors)
                if errors:
                    totals['missing_payloads'] += 1
                    for path in errors:
                        by_field[path.split('.', 1)[1] if '.' in path
                                 else path] += 1
                    if len(samples) < 50:
                        samples.append({'id': record.get('id'), 'kind': kind,
                                        'missing': errors[:3]})
    payload = {'inputs': {'delivery': str(delivery_dir),
                          'contract': str(contract_path),
                          'records_sha256': digest.hexdigest()},
               'totals': dict(sorted(totals.items())),
               'missing_by_field': dict(sorted(by_field.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='payload 必填键审计')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--contract',
                        default='script_model/docs/wire/closure_contract/'
                                'field_contract.json')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.contract, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
