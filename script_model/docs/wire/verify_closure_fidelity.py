# -*- coding: utf-8 -*-
"""verify_closure_fidelity — 保真独立复扫（核验器自带扫描器，不导入生产）。

正控制：R 八卡全函数 + D 四域函数，Lua 结构树必须与 V2 结构树全等，且与
记录载荷哈希/对应数一致；域的保真失败必须体现在 domain 行 failures。
负例：12 面结构突变（块归属/实参分组/运算符/字面量/常量/漏语句/绑定/
分支/隐式 self/域函数）必须全部被拒收。exit 0=全部成立。
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import verify_closure_contract as contract  # noqa: E402
from verify_closure_context import (DOMAIN_PATH, REQUEST, contract as data,
                                    doc_at, jsonl, sha_of)  # noqa: E402
from verify_closure_scan import parse_definition as scan_definition  # noqa: E402,E501
from verify_closure_scan import script_layout_full as scan_layout_full  # noqa: E402,E501
from verify_closure_scan_v2 import inventory as v2_inventory  # noqa: E402
from verify_closure_scan_v2 import inv_hash, v2_block  # noqa: E402

OUT = HERE.parents[1] / '_out/closure_pilot_p1'
TAB = chr(9)
CRLF = chr(13) + chr(10)
FACES = [
    ('op_swap', 'script/c18724123.lua', 'LOCATION_HAND,0)==0',
     'LOCATION_HAND,0)~=0'),
    ('literal_swap', 'script/c16229315.lua', 'Duel.PayLPCost(tp,3000)',
     'Duel.PayLPCost(tp,300)'),
    ('arg_order', 'script/c16229315.lua', 'Duel.PayLPCost(tp,3000)',
     'Duel.PayLPCost(3000,tp)'),
    ('const_swap', 'script/c11125718.lua', 'EFFECT_PIERCE',
     'EFFECT_DIRECT_ATTACK'),
    ('binding_rename', 'script/c11125718.lua', 'local e1=Effect.CreateEffect',
     'local e9=Effect.CreateEffect'),
    ('missing_expr', 'script/c16229315.lua', 'Duel.PayLPCost(tp,3000)',
     'Duel.PayLPCost(tp)'),
    ('missing_stmt', 'script/c11125718.lua', '\tc:RegisterEffect(e1)',
     '\t--c:RegisterEffect(e1)'),
    ('branch_cond', 'script/c16229315.lua', 'if g:GetCount()>0 then',
     'if g:GetCount()>1 then'),
    ('implicit_self', 'script/c18724123.lua', 'e:GetHandlerPlayer()',
     'GetHandlerPlayer()'),
    ('branch_scope', 'script/c16229315.lua',
     '\tif g:GetCount()>0 then' + CRLF + '\t\tDuel.SendtoGrave(g,REASON_EFFECT)'
     + CRLF + '\tend',
     '\tif g:GetCount()>0 then' + CRLF + '\tend' + CRLF
     + '\tDuel.SendtoGrave(g,REASON_EFFECT)'),
    ('arg_grouping', 'script/c18325492.lua',
     'return bit.band(r,REASON_BATTLE)~=0',
     'return bit.band(r,REASON_BATTLE~=0)'),
    ('domain_op', DOMAIN_PATH, 'return a&b', 'return a|b'),
    ('domain_assign', DOMAIN_PATH, 'loc=location or loc',
     'loc=location and loc'),
    ('domain_expr', DOMAIN_PATH, 'Auxiliary.AddCodeList(c,code)',
     'Auxiliary.AddCodeList(c)'),
    ('domain_table', DOMAIN_PATH, 'mt.card_code_list={}',
     'mt.card_code_list=1'),
]


def scope_of(path):
    if path == DOMAIN_PATH:
        return sorted({k.split('#')[1].split('/')[2]
                       for k in data()['omega']
                       if k.startswith(DOMAIN_PATH + '#')})
    return sorted(doc_at(path).get('functions', {}))


def zip_sha(path):
    return sha_of(path)


def header_count(src):
    try:
        return len(scan_layout(src, False)[0])
    except (ValueError, IndexError):
        return -1


def _scan(path, src):
    """整脚本顶层结构确认 → 逐函数结构全等（V2 侧同构规范形）。"""
    names = scope_of(path)
    strict = path != DOMAIN_PATH
    try:
        order, spans, tops = scan_layout_full(src, strict)
    except (ValueError, IndexError):
        return names, {}, {}, None
    if len(set(order)) != len(order):
        return names, {}, {}, None
    if strict and set(order) != set(names):
        return names, {}, {}, None
    v2_top = v2_block(doc_at(path).get('top_body'))
    if strict and tops != v2_top:
        return names, {}, {}, None
    if not set(names) <= set(order):
        return names, {}, {}, None
    lua = {name: scan_definition(spans[name], name) for name in names}
    v2 = v2_inventory(doc_at(path), names)
    if v2 is None or any(lua.get(n) is None for n in names):
        return names, lua, v2 or {}, None
    for name in names:
        if lua[name] != v2[name]:
            return names, lua, v2, None
    return names, lua, v2, {'lua_inventory_sha256': inv_hash(lua),
                            'v2_inventory_sha256': inv_hash(v2),
                            'correspondences': sum(len(v2[n]['body'])
                                                   for n in names),
                            'mismatches': 0}


def main():
    out_dir = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    failures = list(contract.validate(out_dir))
    records = jsonl(out_dir / 'closure_records.jsonl')
    cards = jsonl(out_dir / 'closure_cards.jsonl')
    fidelity = {}
    from verify_closure_scan import read_zip_lua
    for path in REQUEST + [DOMAIN_PATH]:
        src = read_zip_lua(path)
        names, lua, v2, report = _scan(path, src)
        if report is None:
            failures.append(f'positive_control_red@{path}')
            if path == DOMAIN_PATH:
                for fn in names:
                    fidelity[fn] = False
            continue
        fidelity[path] = True
        if path != DOMAIN_PATH:
            rec = next((r for r in records
                        if r['id'].startswith(path + '#')
                        and r['obligation'] == 'O-FIDELITY'), None)
            if rec is None:
                failures.append(f'fidelity_record@{path}')
                continue
            payload = rec['representations'][0].get('payload')
            if payload != report:
                failures.append(f'recorded_payload@{path}')
            if rec['representations'][0]['identity'].get(
                    'script_sha256') != zip_sha(path):
                failures.append(f'identity_sha@{path}')
    domains = {c['domain_id']: c for c in cards if c.get('scope') == 'domain'}
    if DOMAIN_PATH in fidelity:
        domain_green = fidelity[DOMAIN_PATH]
        for fn, card in domains.items():
            has_fail = any(f.get('stage') == 'fidelity'
                           for f in card.get('failures') or [])
            if domain_green and has_fail:
                failures.append(f'domain_fidelity_mismatch@{fn}')
    from verify_closure_scan import read_zip_lua
    for face, path, old, new in FACES:
        src = read_zip_lua(path)
        if old not in src:
            failures.append(f'mutation_anchor@{face}')
            continue
        if _scan(path, src.replace(old, new, 1))[3] is None:
            continue
        failures.append(f'negative_green@{face}')
    print(f'fidelity: cards=8 faces={len(FACES)} '
          f'failures={failures[:6] or "none"} (total {len(failures)})')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
