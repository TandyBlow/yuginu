# -*- coding: utf-8 -*-
"""verify_closure_source_review — 30 键逐键源码抽审记录的独立复核。

每条记录必须：键在 Ω、指针在 V2 可解析、ZIP 正文 SHA 与记录一致、
语句行号处原文包含记录摘录、记录指向同一 source_ptr、且带人工审阅注记。
exit 0=全部成立。
"""
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from verify_closure_context import contract, doc_at, jsonl, sha_of  # noqa: E402
from verify_closure_scan import read_zip_lua  # noqa: E402

TOTAL = 30


def _load(path):
    if path is None:
        path = HERE / 'closure-pilot-source-review30.json'
    return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))


def _excerpt(src, line):
    lines = src.splitlines()
    if not isinstance(line, int) or line < 1 or line > len(lines):
        return None
    return lines[line - 1].strip()


def validate(payload, out_dir=None):
    failures = []
    entries = payload.get('entries') or []
    if payload.get('schema') != 'closure-source-review30-v1':
        failures.append('schema')
    if payload.get('total') != len(entries) or len(entries) != TOTAL:
        failures.append(f'entry_count:{len(entries)}')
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
        path = entry.get('path')
        if path not in sources:
            sources[path] = read_zip_lua(path)
        src = sources[path]
        if entry.get('source_sha256') != sha_of(path) or \
                entry.get('source_sha256') != hashlib.sha256(
                    src.encode('utf-8')).hexdigest():
            failures.append(f'source_sha@{rid}')
        node = doc_at(path)
        if _node(node, entry.get('ptr')) is None:
            failures.append(f'ptr_unresolved@{rid}')
            continue
        line = entry.get('statement_line')
        excerpt = entry.get('lua_excerpt')
        if not isinstance(line, int) or excerpt != _excerpt(src, line):
            failures.append(f'excerpt@{rid}')
        if not isinstance(excerpt, str) or not excerpt:
            failures.append(f'excerpt_empty@{rid}')
        if not isinstance(entry.get('v2_node'), dict):
            failures.append(f'v2_node@{rid}')
        if not isinstance(entry.get('note'), str) or \
                len(entry['note'].strip()) < 20:
            failures.append(f'note@{rid}')
        checks = entry.get('checks') or []
        for need in ('ptr_resolves_to_v2_node', 'source_sha256_matches_zip',
                     'statement_line_holds_excerpt',
                     'record_targets_same_source_ptr'):
            if need not in checks:
                failures.append(f'check_missing@{rid}:{need}')
        if records:
            rec = records.get(rid)
            if rec is None:
                failures.append(f'record_missing@{rid}')
            elif (rec.get('evidence') or {}).get('source_ptr') != \
                    entry.get('ptr'):
                failures.append(f'record_ptr@{rid}')
    return failures


def _node(doc, ptr):
    from verify_closure_common import try_resolve
    return try_resolve(doc, ptr)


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
