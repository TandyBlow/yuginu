#!/usr/bin/env python3
"""自动验证：框架中指定的所有正则模式是否在代码中实现"""
import re, os

framework = open('../ygo_card_scoring_framework.md', 'r', encoding='utf-8').read()

# 读取所有代码
code = ''
for fname in [
    'model/card.py','probability_tables.py','registry/atom_catalog.py',
    'parser/text_parser.py','parser/trigger_detector.py','parser/atom_extractor.py',
    'parser/atom_missing.py','parser/cost_extractor.py','parser/scope_extractor.py',
    'parser/lock_extractor.py','parser/legacy_parser.py','parser/anaphoric_resolver.py',
    'scoring/icp.py','scoring/acc.py','scoring/syn.py','scoring/mat.py','scoring/eff.py',
    'scoring/aggregator.py','synergy/causal_chain.py'
]:
    try:
        with open(fname, 'r', encoding='utf-8') as f:
            code += f.read()
    except:
        pass

# 提取框架中所有 `pattern` 形式的正则
specified = []
for m in re.finditer(r'`(.+?)`', framework):
    pat = m.group(1).strip()
    # 过滤：只保留看起来像正则的（包含正则语法字符）
    if len(pat) >= 6 and any(c in pat for c in '()[]{}|*+?^$\\'):
        specified.append(pat)

print(f"Framework-specified patterns: {len(specified)}")

# 检查每个模式
missing = []
found = 0
for pat in specified:
    try:
        if re.search(re.escape(pat), code) or re.search(pat, code):
            found += 1
        else:
            missing.append(pat)
    except re.error:
        pass  # 不是有效正则，跳过

print(f"Found in code: {found}")
print(f"Missing: {len(missing)}")
print()
if missing:
    print("=== MISSING PATTERNS ===")
    for m in missing[:30]:
        print(f"  {m[:100]}")
os._exit(0 if not missing else 1)
