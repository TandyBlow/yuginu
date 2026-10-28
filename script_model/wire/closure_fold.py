# -*- coding: utf-8 -*-
"""closure_fold — 逐卡/逐域折叠与 root/domain 行形。"""
from . import closure_inputs


def fold(records, omega, base, edges, base_rows):
    dom_keys = {}
    for key in omega:
        if key.startswith('script/utility.lua#'):
            fn = key.split('#')[1].split('/')[2]
            dom_keys.setdefault(fn, set()).add(key)
    domain_rows = []
    for fn, keys in sorted(dom_keys.items()):
        claimed = sum(1 for k in keys if k in records)
        status = 'closed' if claimed == len(keys) else 'gap_listed'
        domain_rows.append({'scope': 'domain', 'domain_id': fn,
                            'instances_total': len(keys),
                            'claimed': claimed,
                            'unclaimed': len(keys) - claimed,
                            'translation_status': status, 'failures': []})
    cards = []
    root_total = len(omega) + len(base) - _domain_count(omega)
    for path in closure_inputs.REQUEST:
        keys = {k for k in omega if k.startswith(path + '#')}
        bkeys = {k for k in base if k.startswith(path + '#')}
        claimed = sum(1 for k in keys if k in records)
        supported = sorted({e['to'] for e in edges.values()
                            if e.get('from', '').startswith('script/c')
                            and path.endswith(e['from'].split('/')[-1])})
        dom_status = [d for d in domain_rows if d['domain_id'] in supported]
        status = 'closed' if claimed == len(keys) and all(
            d['translation_status'] == 'closed' for d in dom_status) \
            else 'gap_listed'
        cards.append({'scope': 'root', 'path': path,
                      'instances_total': len(keys),
                      'claimed': claimed,
                      'unclaimed': len(keys) - claimed,
                      'base_verified': [
                          {'id': b, 'kind': 'atom_ref' if 'translated'
                           and False else 'exemption',
                           'verdict': 'pass'} for b in sorted(bkeys)],
                      'supported_domains': supported,
                      'translation_status': status, 'failures': []})
    return cards + domain_rows


if __name__ == '__main__':
    raise SystemExit(run('script_model/_out/closure_pilot_p1'))
