# -*- coding: utf-8 -*-
"""build_closure_source_review — 生成/续写 30 键逐键源码抽审记录。

每条记录锁定：Ω 键、源指针、函数、义务、表示类型、ZIP 正文 SHA、所在语句
行号、Lua 原文摘录、V2 节点摘录、机械核对项清单与**人工审阅注记**。
注记由审阅者写入已入库文件，重跑生成器时按 id 携带，不覆盖。
"""
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from script_model.wire import closure_inputs, closure_runmeta, closure_v2  # noqa
from script_model.wire.closure_fidelity import read_zip_lua  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
TARGET = HERE / 'closure-pilot-source-review30.json'
TOTAL = 30


def _omega():
    contract = closure_inputs.load_contract()
    omega, _base, _edges, _cls, _rows = closure_inputs.load_roster()
    return sorted(omega), contract


def _records(out_dir):
    path = pathlib.Path(out_dir) / 'closure_records.jsonl'
    return {rec['id']: rec for rec in (json.loads(line) for line in
                                      path.read_text(encoding='utf-8')
                                      .splitlines() if line)}


def _select(keys, obligations):
    """keys 排序后按义务/根卡/域函数/等距补足选 30 键（obligations: key→义务）。"""
    picked = []
    for ob in sorted(set(obligations.values())):  # 覆盖全部义务
        hit = next((k for k in keys if obligations.get(k) == ob), None)
        if hit and hit not in picked:
            picked.append(hit)
    for path in closure_inputs.REQUEST:  # 覆盖全部根卡
        hit = next((k for k in keys if k.startswith(path + '#')
                    and k not in picked), None)
        if hit:
            picked.append(hit)
    for fn in sorted(closure_inputs.DOMAIN_FNS):  # 覆盖全部域函数
        prefix = 'script/utility.lua#/functions/' + fn + '/'
        hit = next((k for k in keys if k.startswith(prefix)
                    and k not in picked), None)
        if hit:
            picked.append(hit)
    rest = [k for k in keys if k not in picked]
    step = max(1, len(rest) // max(1, TOTAL - len(picked)))
    for key in rest[::step]:
        if len(picked) >= TOTAL:
            break
        picked.append(key)
    return picked[:TOTAL]


def _node(path, ptr):
    return closure_v2.try_node(path, ptr)


def _span(path, ptr):
    """指针向上找最近带行号的语句节点。"""
    parts = ptr.lstrip('/').split('/')
    for cut in range(len(parts), 0, -1):
        node = _node(path, '/' + '/'.join(parts[:cut]))
        if isinstance(node, dict) and isinstance(node.get('span'), int):
            return node['span']
    return None


def _first_definition(src):
    """整脚本键（/source）：取首个顶层函数定义所在行。"""
    for i, line in enumerate(src.splitlines(), start=1):
        if line.startswith('function '):
            return i
    return None


def _excerpt(src, line):
    if not line:
        return None
    lines = src.splitlines()
    if line > len(lines):
        return None
    return lines[line - 1].strip()


def entry(key, records, contract, sources, zip_sha):
    path, ptr = key.split('#')[0], key.split('#')[1]
    sha = hashlib.sha256(sources[path].encode('utf-8')).hexdigest()
    node = _node(path, ptr)
    rec = records.get(key) or {}
    rep = (rec.get('representations') or [{}])[0]
    line = _span(path, ptr) or (_first_definition(sources[path])
                                 if ptr == '/source' else None)
    return {
        'id': key, 'path': path, 'ptr': ptr,
        'function': ptr.split('/')[2] if ptr.startswith('/functions/')
        else None,
        'obligation': (records.get(key) or {}).get('obligation')
        or key.split('#')[2],
        'representation': rep.get('kind'),
        'source_sha256': sha,
        'zip_sha256': zip_sha,
        'statement_line': line,
        'lua_excerpt': _excerpt(sources[path], line),
        'v2_node': node,
        'checks': ['ptr_resolves_to_v2_node', 'source_sha256_matches_zip',
                   'statement_line_holds_excerpt',
                   'record_targets_same_source_ptr'],
        'note': '',
    }


def main(out_dir):
    keys, contract = _omega()
    records = _records(out_dir)
    zip_sha = closure_runmeta.inputs()['lua_zip_sha256']
    sources = {}
    for key in keys:
        path = key.split('#')[0]
        if path not in sources:
            sources[path] = read_zip_lua(path)
    previous = {}
    if TARGET.is_file():
        for old in json.loads(TARGET.read_text(encoding='utf-8'))['entries']:
            previous[old['id']] = old.get('note') or ''
    obligations = {key: (records.get(key) or {}).get('obligation')
                   or key.split('#')[2] for key in keys}
    entries = []
    for key in _select(keys, obligations):
        item = entry(key, records, contract, sources, zip_sha)
        item['note'] = previous.get(item['id'], '')
        entries.append(item)
    payload = {'schema': 'closure-source-review30-v1', 'total': len(entries),
               'selection': '义务全覆盖 + 全根卡 + 全域函数 + 等距补足',
               'entries': entries}
    TARGET.write_text(json.dumps(payload, ensure_ascii=False, indent=1,
                                 sort_keys=True) + '\n', encoding='utf-8',
                      newline='\n')
    print(f'entries={len(entries)} notes='
          f'{sum(1 for e in entries if e["note"])} -> {TARGET}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1
         else ROOT / 'script_model/_out/closure_pilot_p1')
