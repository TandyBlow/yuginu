# -*- coding: utf-8 -*-
"""endpoints_stage — 终点切片的中性对账（比较阶段才读合同文件）。

对账口径不是「生产 vs 独立」，而是「源码实际用到的终点 vs 冻结合同登记表」：
- 合同登记的引擎终点与库函数域，逐个取出可被调用的名字；
- 每个源码调用点按名字归类：`in_contract` / `out_of_contract`；
- 结果只回答「合同覆盖了多少调用点、合同外最常见的是哪些」，不评价合同该不该扩。
"""
import json
import pathlib

CONTRACT = pathlib.Path(__file__).resolve().parents[1] / 'closure_contract'
LIB_PREFIX = {'aux': 'Auxiliary.', 'Auxiliary': 'Auxiliary.'}


def contract_endpoints():
    """→ (引擎终点名集合, 库函数域名集合, 合同条目数)。"""
    data = json.loads((CONTRACT / 'primitive_contract.json').read_text('utf-8'))
    engine = set()
    for entry in data.get('engine_endpoints') or []:
        sig = entry.get('sig') or ''
        head = sig.split('(')[0].strip()
        if ':' in head:
            engine.add(head.split(':')[-1])
        elif '.' in head:
            engine.add(head)
        else:
            engine.add(head)
    libs = set()
    for entry in data.get('lib_domain_functions') or []:
        domain = entry.get('domain') or ''
        if domain:
            libs.add(domain)
            libs.add(domain.split('.')[-1])
    return engine, libs, len(data.get('engine_endpoints') or []) + \
        len(data.get('lib_domain_functions') or [])


def in_contract(endpoint, engine, libs):
    """源码终点名是否被合同登记（方法名 / 接收者.名字 / 库域名或其短名）。"""
    if not endpoint:
        return False
    if endpoint in engine or endpoint in libs:
        return True
    if '.' in endpoint:
        receiver, _, name = endpoint.rpartition('.')
        if receiver in LIB_PREFIX:
            return f'{LIB_PREFIX[receiver]}{name}' in libs or name in libs
        return endpoint in engine
    return False


def classify(counts, engine, libs):
    sites_in = 0
    sites_out = 0
    outside = {}
    inside = {}
    for endpoint, count in counts.items():
        if in_contract(endpoint, engine, libs):
            sites_in += count
            inside[endpoint] = count
        else:
            sites_out += count
            outside[endpoint] = count
    top_outside = sorted(outside.items(), key=lambda kv: -kv[1])[:20]
    return {'sites_in_contract': sites_in, 'sites_out_of_contract': sites_out,
            'distinct_in_contract': len(inside),
            'distinct_out_of_contract': len(outside),
            'top_out_of_contract': top_outside}


def summarize(payload, contract_counts):
    """全池汇总（payload 为逐脚本终点计数的合并）。"""
    engine, libs, entries = contract_endpoints()
    totals = {}
    for path, data in payload.items():
        for endpoint, count in data.items():
            totals[endpoint] = totals.get(endpoint, 0) + count
    result = classify(totals, engine, libs)
    result['contract_entries'] = entries
    result['distinct_endpoints'] = len(totals)
    result['sites_total'] = sum(totals.values())
    return result


def negative_in_contract(endpoint, engine, libs):
    """负控制：把合同内终点改名后必须判为合同外。"""
    renamed = endpoint + '__not_in_contract'
    return {'name': 'rename_endpoint', 'before': endpoint, 'after': renamed,
            'expected': 'out_of_contract',
            'detected': not in_contract(renamed, engine, libs) and
                        in_contract(endpoint, engine, libs)}


def negative_invent_engine(endpoint, engine, libs):
    """负控制：把合同条目本身改坏后，原本合同内的终点必须掉出合同。"""
    broken_engine = {name + '__broken' for name in engine}
    return {'name': 'break_contract_entry', 'before': endpoint,
            'expected': 'out_of_contract',
            'detected': not in_contract(endpoint, broken_engine, libs)}


def run_negatives(sample_endpoint):
    engine, libs, _entries = contract_endpoints()
    return {'rename_endpoint': negative_in_contract(sample_endpoint, engine,
                                                    libs),
            'break_contract_entry': negative_invent_engine(sample_endpoint,
                                                           engine, libs)}
