# -*- coding: utf-8 -*-
"""ruling_candidates — 裁定选项表所需的**完整枚举**（码册/端点/动作）。

三个枚举都从冻结输入重算，不查旧报告：
1. `code_roster`：全池 `SetType`+`SetCode` 组合（effect_type|code），按调用次数
   排序，并给出「按命名约定推得」的候选 class（EVENT_*→event_trigger，
   EFFECT_TYPE_* 单类型下的 EFFECT_*→按前缀归类），供裁定「码册扩到什么」；
2. `endpoints`：总账里出现但不在合同 primitive 里的方法名（含调用形态计数）；
3. `actions`：O-ACTION 位点里既不在 engine_action_wired 也不在其它 primitive
   的方法名（含计数）。

输出 `ruling-candidates-v1.json`；`--check` 用同一次重算复核文件（计数、键集
一致），不一致即 exit 1。这里只做枚举，不做任何闭合或扩表决定。
"""
import argparse
import json
import pathlib
import sys

from script_model.wire import (closure_actions, closure_inputs, closure_pool,
                               closure_rules, closure_v2)

CLASS_HINTS = (('EVENT_', 'event_trigger'), ('EFFECT_', 'rule_modifier'))


def _class_hint(effect_type, code):
    for prefix, label in CLASS_HINTS:
        if code.startswith(prefix):
            return label
    return 'unclassified'


def code_roster_counts():
    counts = {}
    for path, _rows in closure_pool._ledger_groups():
        doc = closure_v2.doc(path) or {}
        for name, fndef in doc.get('functions', {}).items():
            types, codes = {}, {}
            for stmt in fndef.get('body', {}).get('body', []):
                expr = stmt.get('expr') if isinstance(stmt, dict) else None
                if not expr or expr.get('node') != 'Invoke':
                    continue
                var = (expr.get('obj') or {}).get('id')
                args = expr.get('args') or []
                if expr.get('method') == 'SetType' and args:
                    consts = []
                    _consts(args[0], consts)
                    types[var] = '+'.join(consts)
                elif expr.get('method') == 'SetCode' and args:
                    code = args[0].get('name') if \
                        args[0].get('node') == 'ConstRef' else None
                    if code:
                        codes.setdefault(var, []).append(code)
            for var, effect_type in types.items():
                for code in codes.get(var, []):
                    key = f'{effect_type}|{code}'
                    counts[key] = counts.get(key, 0) + 1
        closure_v2._cache.clear()
    return counts


def _consts(node, out):
    if not isinstance(node, dict):
        return
    if node.get('node') == 'ConstRef':
        out.append(node.get('name'))
    elif node.get('node') == 'BinOp' and node.get('op') == '+':
        _consts(node.get('lhs'), out)
        _consts(node.get('rhs'), out)


def _bucket(callee, rules):
    """方法归属桶：Duel/库命名空间/标准库/本地接收者。"""
    from script_model.wire.closure_rules import method_of
    receiver = callee.get('receiver_lexical')
    std = {method_of(e['sig']) for e in
           rules.primitives.get('lua_std_primitives', [])}
    method = callee.get('method') or ''
    if receiver == 'Duel':
        return 'engine'
    if receiver in ('aux', 'Auxiliary'):
        return 'library'
    if method in std:
        return 'std'
    if receiver in ('string', 'table', 'math', 'ipairs', 'pairs', 'tostring',
                    'tonumber', 'type', 'next', 'select'):
        return 'std'
    return 'local'


def scan_ledger(rules):
    """一次总账扫描同时得到：合同外端点计数、O-ACTION 方法计数。"""
    from script_model.wire.closure_rules import method_of
    known = {method_of(e['sig'])
             for section in ('engine_endpoints', 'lib_domain_functions',
                             'lib_refs_non_domain', 'lua_std_primitives')
             for e in rules.primitives.get(section, [])}
    wired = {method_of(e['sig']) for e in
             rules.primitives.get('engine_endpoints', [])
             if e.get('kind') == 'engine_action_wired'}
    endpoints, forms, actions = {}, {}, {}
    for _path, rows in closure_pool._ledger_groups():
        for row in rows:
            callee = row.get('callee') or {}
            method = callee.get('method')
            if method is None:
                continue
            action_here = any(
                inst['obligation'] == 'O-ACTION' and
                inst['status'] in ('gap', 'unproven')
                for inst in row['translation'])
            if action_here and method not in wired:
                key = method if method in known else f'{method} (合同外)'
                actions[key] = actions.get(key, 0) + 1
            if method not in known:
                bucket = f'{_bucket(callee, rules)}:{method}'
                endpoints[bucket] = endpoints.get(bucket, 0) + 1
                form = callee.get('form') or 'call'
                forms.setdefault(bucket, {})
                forms[bucket][form] = forms[bucket].get(form, 0) + 1
    return endpoints, forms, actions


def build(progress=2000):
    rules = closure_rules.Rules(closure_inputs.load_contract())
    closure_actions.bind(rules)
    codes = code_roster_counts()
    endpoints, forms, actions = scan_ledger(rules)
    payload = {
        'schema': 'ruling-candidates-v1',
        'code_roster': {
            'pairs_total': len(codes),
            'sites_total': sum(codes.values()),
            'entries': [{'pair': pair,
                         'sites': count,
                         'class_hint': _class_hint(*pair.split('|', 1))}
                        for pair, count in sorted(codes.items(),
                                                  key=lambda kv: (-kv[1],
                                                                  kv[0]))]},
        'endpoints': {
            'methods_total': len(endpoints),
            'sites_total': sum(endpoints.values()),
            'entries': [{'bucket_method': key, 'sites': count,
                         'forms': forms[key]}
                        for key, count in sorted(endpoints.items(),
                                                 key=lambda kv: (-kv[1],
                                                                 kv[0]))]},
        'actions': {
            'methods_total': len(actions),
            'sites_total': sum(actions.values()),
            'entries': [{'method': method, 'sites': count}
                        for method, count in sorted(actions.items(),
                                                    key=lambda kv: (-kv[1],
                                                                    kv[0]))]},
    }
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=None)
    parser.add_argument('--check', default=None)
    args = parser.parse_args(argv)
    payload = build()
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
    if args.check:
        current = json.loads(pathlib.Path(args.check).read_text('utf-8'))
        if current != payload:
            print('FAIL: artifact differs from recomputation')
            return 1
        print('check: artifact matches recomputation')
        return 0
    if args.out:
        pathlib.Path(args.out).write_text(text + '\n', encoding='utf-8',
                                          newline='\n')
    print(json.dumps({key: {k: v for k, v in payload[key].items()
                            if k != 'entries'}
                      for key in ('code_roster', 'endpoints', 'actions')},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
