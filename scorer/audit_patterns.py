#!/usr/bin/env python3
"""框架中所有正则模式 vs 代码实现——自动对比"""
import re, sys

framework = open('../ygo_card_scoring_framework.md', 'r', encoding='utf-8').read()
code = ''
for fn in ['model/card.py','probability_tables.py','parser/trigger_detector.py',
           'parser/atom_extractor.py','parser/atom_missing.py','parser/cost_extractor.py',
           'parser/scope_extractor.py','parser/lock_extractor.py',
           'scoring/icp.py','scoring/acc.py','scoring/syn.py','scoring/mat.py','scoring/eff.py']:
    code += open(fn, 'r', encoding='utf-8').read()

# Extract backtick-delimited patterns that look like regex
specified = []
for m in re.finditer(r'`(.+?)`', framework):
    p = m.group(1).strip()
    if len(p) >= 6:
        # Check if it looks like a regex (has regex metacharacters)
        regex_chars = set('()[]{}|*+?^$')
        if any(c in p for c in regex_chars) and '\\\\' not in p[:2]:
            specified.append(p)

found = 0
missing = []
for p in specified:
    try:
        if re.search(re.escape(p), code) or re.search(p, code):
            found += 1
        else:
            missing.append(p[:100])
    except re.error:
        pass

result = f'Total: {len(specified)}, Found: {found}, Missing: {len(missing)}\n'
for m in missing[:25]:
    result += f'  MISS: {m}\n'

with open('_audit_result.txt', 'w', encoding='utf-8') as f:
    f.write(result)
print('Done - see _audit_result.txt')
