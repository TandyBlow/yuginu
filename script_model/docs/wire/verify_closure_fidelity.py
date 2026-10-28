# -*- coding: utf-8 -*-
"""verify_closure_fidelity — 保真报告复算与负例矩阵（Lua 侧独立扫描）。

正控制：R 八卡全函数 + D 四域函数，报告必须绿且与记录载荷逐字段相等；
记录 identity SHA 与冻结 zip 正文一致；Lua 顶层函数数须等于 V2 函数数。
负例矩阵（运算符/字面量/常量/实参顺序/漏表达式/漏语句/绑定换名/分支
条件/隐式 self/域函数）必须全部被保真核心判据拒收（返回 None）。
exit 0=全部成立。
"""
import hashlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from script_model.wire.closure_fidelity import lua_inventory, read_zip_lua
from script_model.wire.closure_fidelity_v2 import inv_hash, report
from script_model.wire.closure_v2 import doc

OUT = HERE.parents[1] / '_out/closure_pilot_p1'
REQUEST = [f'script/c{n}.lua' for n in
           (11125718, 18724123, 64342551, 26439287, 68018709, 18325492,
            64892035, 16229315)]
DOMAIN = 'script/utility.lua'
FUNC_HEAD = re.compile(r'^function ([\w.]+)\(', re.M)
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
    ('domain_op', DOMAIN, 'return a&b', 'return a|b'),
    ('domain_lit', DOMAIN, 'function Auxiliary.TRUE()' + CRLF + TAB
     + 'return true', 'function Auxiliary.TRUE()' + CRLF + TAB
     + 'return false'),
    ('domain_expr', DOMAIN, 'Auxiliary.AddCodeList(c,code)',
     'Auxiliary.AddCodeList(c)'),
]


def jsonl(path):
    return [json.loads(line) for line in pathlib.Path(path).read_text(
        encoding='utf-8').splitlines() if line]


def scope_of(path):
    if path == DOMAIN:
        rows = jsonl(HERE / 'closure_contract/domain_roster.jsonl')
        names = {r['id'].split('#')[1].split('/')[2] for r in rows
                 if r.get('section') == 'key'
                 and r['id'].startswith(DOMAIN + '#')}
        return sorted(names)
    return sorted(doc(path).get('functions', {}))


def zip_sha(path):
    return hashlib.sha256(read_zip_lua(path).encode('utf-8')).hexdigest()


def header_count(src):
    return len(FUNC_HEAD.findall(src))


def main():
    out_dir = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    failures = []
    records = [r for r in jsonl(out_dir / 'closure_records.jsonl')
               if r['obligation'] == 'O-FIDELITY']
    seen = set()
    for rec in records:
        path = rec['id'].split('#')[0]
        seen.add(path)
        names = scope_of(path)
        payload = rec['representations'][0]['payload']
        src = read_zip_lua(path)
        if path != DOMAIN and header_count(src) != len(names):
            failures.append(f'lua_function_count@{path}')
        expect = report(src, doc(path), names)
        if expect is None:
            failures.append(f'positive_control_red@{path}')
            continue
        if payload != expect:
            failures.append(f'recorded_payload@{path}')
        if inv_hash(lua_inventory(src, names)) != expect[
                'lua_inventory_sha256']:
            failures.append(f'lua_hash_mismatch@{path}')
        ident = rec['representations'][0]['identity']
        if ident.get('script_sha256') != zip_sha(path):
            failures.append(f'identity_sha@{path}')
    if seen != set(REQUEST):
        failures.append(f'fidelity_scope@{sorted(set(REQUEST) - seen)}')
    for face, path, old, new in FACES:
        src = read_zip_lua(path)
        if old not in src:
            failures.append(f'mutation_anchor@{face}')
            continue
        if report(src.replace(old, new, 1), doc(path), scope_of(path)) is None:
            continue
        failures.append(f'negative_green@{face}')
    print(f'fidelity: cards={len(records)} faces={len(FACES)} '
          f'failures={failures or "none"}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
