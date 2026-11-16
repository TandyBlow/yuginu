# -*- coding: utf-8 -*-
"""negatives_stage — 切片负控制：定点变异必须被独立端或比较端捕获。

每个用例记录：变异点（源行/片段）、变异前后差异、预期诊断、实际诊断、是否
检出。只有实际诊断等于预期类别才算检出；「稳定报错但报的不是预设错误」不算。

用例覆盖指令要求的三种错误：
- 漏译：删掉一个校准位点（应变成「生产有、独立无」）；
- 错参：交换两个实参（独立签名应不再等于生产签名）；
- 凭空增译：注入一个不存在的动态调用（应变成「独立有、生产无」）。
"""
from second_impl import slice_norm, slice_sites

from . import compare_stage, prod_nodes


def _sig_of(src, call_text, line=None):
    for node in slice_sites.call_nodes(src):
        if node.get('text') == call_text and (line is None or
                                              node.get('line') == line):
            return slice_norm.mine_sig(node)
    return ('missing',)


def _first_dynamic(src):
    for site in slice_sites.sites_of(src):
        if site['shape'] in ('call_of_call', 'index_call'):
            return site
    return None


def case_drop(site, src):
    """漏译：把该位点的调用文本整段删掉。"""
    mutated = src.replace(site['call_text'], 'false', 1)
    after = slice_sites.sites_of(mutated)
    still = [s for s in after if s['shape'] == site['shape'] and
             s['line'] == site['line'] and s['call_text'] == site['call_text']]
    expected = 'independent_view_loses_site'
    detected = not still
    return {'expected': expected,
            'detected': detected,
            'observed': ('site_removed' if detected else 'site_still_present'),
            'before': {'call_text': site['call_text'], 'line': site['line']},
            'after': {'dynamic_sites': len([s for s in after if s['shape'] in
                                            ('call_of_call', 'index_call')])},
            'mutation': f"replace {site['call_text']!r} with 'false' (1x)"}


def case_swap(site, src):
    """错参/错目标：改掉被调链里的一个实参表达式（两参则交换，一参则替换）。"""
    args = site['args']
    text = site['call_text']
    if len(args) >= 2:
        left, right = args[0]['text'], args[1]['text']
        old = f'({left},{right})'
        new = f'({right},{left})'
        change = f'swap args {left}/{right}'
    elif args:
        current = args[0]['text']
        replacement = next(name for name in ('tp', 'c', 'g', 'tc')
                           if name != current)
        old = f'({current})'
        new = f'({replacement})'
        change = f'replace arg {current}->{replacement}'
    else:
        inner = site.get('inner_arg_texts') or []
        if not inner:
            return None
        old = site.get('callee_text') or text
        new = old.replace(inner[0], 'c', 1)
        change = f'replace inner arg {inner[0]}->c'
    mutated = src.replace(old, new, 1)
    before_sig = _sig_of(src, text, site['line'])
    after_sites = [s for s in slice_sites.sites_of(mutated)
                   if s['shape'] == site['shape'] and s['line'] == site['line']]
    after_sig = _sig_of(mutated, after_sites[0]['call_text'],
                        site['line']) if after_sites else ('missing',)
    detected = bool(after_sites) and after_sig != before_sig
    return {'expected': 'signature_changes_under_arg_edit',
            'detected': detected,
            'observed': ('signature_changed' if detected else
                         'signature_unchanged'),
            'before': {'signature': repr(before_sig), 'change': change},
            'after': {'signature': repr(after_sig)},
            'mutation': f'replace {old!r} with {new!r} (1x)'}


def case_invent(src):
    """凭空增译：在不含动态调用的行后注入一个 chained call。"""
    lines = src.splitlines()
    anchor = next(i for i, line in enumerate(lines) if line.strip() == 'end')
    injected = lines[:anchor] + [
        'aux.NecroValleyFilter()(nil) -- injected by negative control'
    ] + lines[anchor:]
    mutated = '\n'.join(injected) + '\n'
    before = [s for s in slice_sites.sites_of(src)
              if s['shape'] in ('call_of_call', 'index_call')]
    after = [s for s in slice_sites.sites_of(mutated)
             if s['shape'] in ('call_of_call', 'index_call')]
    expected = 'independent_view_gains_site'
    detected = len(after) == len(before) + 1
    return {'expected': expected,
            'detected': detected,
            'observed': f'dynamic_sites {len(before)}->{len(after)}',
            'before': {'dynamic_sites': len(before)},
            'after': {'dynamic_sites': len(after),
                      'injected': 'aux.NecroValleyFilter()(nil)'},
            'mutation': f'insert injected chained call before line {anchor + 1}'}


def case_compare_flags(site, src):
    """比较端必须把变异后的独立结果标成与生产不一致。"""
    from script_model.wire import closure_v2
    path = 'script/c10426067.lua'
    doc = closure_v2.doc(path)
    calls = prod_nodes.production_calls(doc)
    mutated = src.replace(site['call_text'],
                          site['call_text'].replace('(tc)', '(tp)', 1), 1)
    mine = compare_stage._slice_only(slice_sites.sites_of(mutated))
    rows = compare_stage.compare_script(path, mine, calls,
                                        slice_sites.call_nodes(mutated),
                                        compare_stage._line_of_span)
    statuses = {row['status'] for row in rows}
    detected = bool(statuses - {'matched'})
    return {'expected': 'comparator_reports_difference',
            'detected': detected,
            'observed': sorted(statuses),
            'before': {'statuses': ['matched']},
            'after': {'statuses': sorted(statuses)},
            'mutation': "replace '(tc)' with '(tp)' in the chained call"}


def run_all(source_loader):
    path = 'script/c10426067.lua'
    src = source_loader(path)
    site = _first_dynamic(src)
    if site is None:
        return {'schema': 'second-impl-slice-negatives-v1',
                'cases': {'fixture': {'detected': False,
                                      'observed': 'no dynamic site in fixture'}}}
    cases = {}
    for name, result in (('drop_site', case_drop(site, src)),
                         ('swap_args', case_swap(site, src)),
                         ('invent_site', case_invent(src)),
                         ('compare_flags', case_compare_flags(site, src))):
        if result is not None:
            result['fixture'] = {'path': path, 'line': site['line'],
                                 'call_text': site['call_text']}
            cases[name] = result
    return {'schema': 'second-impl-slice-negatives-v1',
            'source': {'zip_sha256': 'sha256-of-zip-recorded-by-driver'},
            'cases': cases}
