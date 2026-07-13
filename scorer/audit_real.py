#!/usr/bin/env python3
"""精确过滤：只检查框架中的实际正则模式"""
import re, sys

framework = open('../ygo_card_scoring_framework.md', 'r', encoding='utf-8').read()
code = ''
for fn in ['model/card.py','probability_tables.py','parser/trigger_detector.py',
           'parser/atom_extractor.py','parser/atom_missing.py','parser/cost_extractor.py',
           'parser/scope_extractor.py','parser/lock_extractor.py',
           'scoring/icp.py','scoring/acc.py','scoring/syn.py','scoring/mat.py','scoring/eff.py']:
    code += open(fn, 'r', encoding='utf-8').read()

specified = []
for m in re.finditer(r'`(.+?)`', framework):
    p = m.group(1).strip()
    if len(p) < 6: continue
    # Exclude: templates with {NAME}, {N}, etc
    if re.search(r'\{[A-Z]', p): continue
    # Exclude: pseudocode/descriptions (non-regex syntax)
    if re.search(r'→|：|。|，|值|函数|计算|公式|返回|参数', p): continue  
    # Must contain actual regex syntax
    if not re.search(r'[\(\)\[\]\|\*\+\?\.\^]', p): continue
    specified.append(p)

found = 0; missing = []
for p in specified:
    try:
        if re.search(re.escape(p), code) or re.search(p, code): found += 1
        else: missing.append(p)
    except re.error: pass

result = f'Real regex patterns: {len(specified)}, Found: {found}, Missing: {len(missing)}\n\n'
for m in missing:
    result += f'  MISS: {m[:120]}\n'

with open('_audit_real.txt', 'w', encoding='utf-8') as f:
    f.write(result)
print(result[:2000])
