# -*- coding: utf-8 -*-
"""verify_closure_source_review — 30 键逐键源码抽审记录的独立复核。

证据链必须自洽：id 与 path/ptr/义务三段一致、义务取自记录字段且在冻结
14 类义务内、表示类型与记录一致、ZIP 正文 SHA 与该卡正文一致且与冻结 zip
哈希相符、保存的 V2 子树与实际目标逐字段（类型敏感）全等、语句行号处原文
含所存摘录、记录 evidence.source_ptr 指同一节点、覆盖集合声明成立。
exit 0=全部成立。
"""
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from verify_closure_common import try_resolve  # noqa: E402
from verify_closure_context import (DOMAIN_PATH, REQUEST, contract, doc_at,
                                    jsonl, sha_of)  # noqa: E402
from verify_closure_contract_nested import strict_eq  # noqa: E402
from verify_closure_contract_schema import OBLIGATIONS  # noqa: E402
from verify_closure_scan import read_zip_lua  # noqa: E402

TOTAL = 30
ZIP_SHA = 'daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef'
SELECTION = '义务全覆盖 + 全根卡 + 全域函数 + 等距补足'


def _load(path):
    if path is None:
        path = HERE / 'closure-pilot-source-review30.json'
    return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))


def _excerpt(src, line):
    lines = src.splitlines()
    if not isinstance(line, int) or line < 1 or line > len(lines):
        return None
    return lines[line - 1].strip()


def _statement_line(doc, ptr):
    parts = ptr.lstrip('/').split('/')
    for cut in range(len(parts), 0, -1):
        node = try_resolve(doc, '/' + '/'.join(parts[:cut]))
        if isinstance(node, dict) and isinstance(node.get('span'), int):
            return node['span']
    return None


def _first_definition(src):
    for i, line in enumerate(src.splitlines(), start=1):
        if line.startswith('function '):
            return i
    return None


def _identity_failures(entry, records):
    rid = entry.get('id') or ''
    parts = rid.split('#')
    if len(parts) < 3:
        return [f'id_shape@{rid}']
    path, ptr, obligation = parts[0], parts[1], parts[2]
    out = []
    if path != entry.get('path') or ptr != entry.get('ptr'):
        out.append(f'id_path_ptr@{rid}')
    if obligation != entry.get('obligation'):
        out.append(f'id_obligation@{rid}')
    if obligation not in OBLIGATIONS:
        out.append(f'obligation_unknown@{rid}')
    if records:
        rec = records.get(rid)
        if rec is None:
            out.append(f'record_missing@{rid}')
            return out
        if rec.get('obligation') != obligation:
            out.append(f'record_obligation@{rid}')
        kinds = [r.get('kind') for r in rec.get('representations') or []]
        if kinds != [entry.get('representation')]:
            out.append(f'representation@{rid}')
        if (rec.get('evidence') or {}).get('source_ptr') != ptr:
            out.append(f'record_ptr@{rid}')
    return out


def _node_failures(entry, doc, src):
    rid = entry.get('id')
    out = []
    node = try_resolve(doc, entry.get('ptr'))
    if node is None:
        return [f'ptr_unresolved@{rid}']
    if not strict_eq(entry.get('v2_node'), node):
        out.append(f'v2_node@{rid}')
    line = entry.get('statement_line')
    want = _statement_line(doc, entry['ptr'])
    if want is None and entry['ptr'] == '/source':
        want = _first_definition(src)
    if not isinstance(line, int) or line != want:
        out.append(f'statement_line@{rid}')
    excerpt = entry.get('lua_excerpt')
    if not isinstance(excerpt, str) or not excerpt or \
            excerpt != _excerpt(src, line):
        out.append(f'excerpt@{rid}')
    return out


def validate(payload, out_dir=None):
    failures = []
    entries = payload.get('entries') or []
    if payload.get('schema') != 'closure-source-review30-v1':
        failures.append('schema')
    if payload.get('total') != len(entries) or len(entries) != TOTAL:
        failures.append(f'entry_count:{len(entries)}')
    if payload.get('selection') != SELECTION:
        failures.append('selection_declared')
    omega = contract()['omega']
    records = {}
    if out_dir is not None:
        records = {r['id']: r for r in jsonl(
            pathlib.Path(out_dir) / 'closure_records.jsonl')}
    sources, seen = {}, set()
    for entry in entries:
        rid = entry.get('id')
        if rid not in omega:
            failures.append(f'id_not_in_omega@{rid}')
            continue
        if rid in seen:
            failures.append(f'duplicate_entry@{rid}')
        seen.add(rid)
        failures.extend(_identity_failures(entry, records))
        path = entry.get('path')
        if path not in sources:
            sources[path] = read_zip_lua(path)
        src = sources[path]
        if entry.get('source_sha256') != sha_of(path) or \
                entry.get('source_sha256') != hashlib.sha256(
                    src.encode('utf-8')).hexdigest():
            failures.append(f'source_sha@{rid}')
        if entry.get('zip_sha256') != ZIP_SHA:
            failures.append(f'zip_sha@{rid}')
        failures.extend(_node_failures(entry, doc_at(path), src))
        if not isinstance(entry.get('note'), str) or \
                len(entry['note'].strip()) < 30:
            failures.append(f'note@{rid}')
        checks = entry.get('checks') or []
        for need in ('ptr_resolves_to_v2_node', 'source_sha256_matches_zip',
                     'statement_line_holds_excerpt',
                     'record_targets_same_source_ptr'):
            if need not in checks:
                failures.append(f'check_missing@{rid}:{need}')
    failures.extend(_coverage_failures(entries))
    return failures


def _coverage_failures(entries):
    out = []
    obligations = {e.get('obligation') for e in entries}
    want = {key.split('#')[2] for key in contract()['omega']} & OBLIGATIONS
    if obligations != want:
        out.append('coverage_obligations')
    roots = {e['path'] for e in entries if not e['path'] == DOMAIN_PATH}
    if roots != set(REQUEST):
        out.append('coverage_roots')
    domains = {e['ptr'].split('/')[2] for e in entries
               if e['path'] == DOMAIN_PATH}
    if domains != {k.split('#')[1].split('/')[2]
                   for k in contract()['omega']
                   if k.startswith(DOMAIN_PATH + '#')}:
        out.append('coverage_domains')
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    target = argv[0] if argv and not argv[0].isdigit() else None
    out_dir = argv[1] if len(argv) > 1 else (
        HERE.parents[1] / '_out/closure_pilot_p1')
    failures = validate(_load(target), out_dir)
    print(f'source-review: keys={TOTAL} '
          f'failures={failures[:6] or "none"} (total {len(failures)})')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
