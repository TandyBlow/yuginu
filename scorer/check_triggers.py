#!/usr/bin/env python3
"""从框架§2.4提取所有触发条件正则，逐个验证是否在代码中"""
import re

framework = open('../ygo_card_scoring_framework.md', 'r', encoding='utf-8').read()
code = open('parser/trigger_detector.py', 'r', encoding='utf-8').read()

# Find §2.4 section
idx = framework.find('### 2.4 触发条件')
section = framework[idx:idx+15000]

# Extract all patterns from the event tuples: (r'pattern', TC.XXX)
# and from table rows with pattern: "pattern"
patterns = set()

# Method 1: event tuples in trigger rules
for m in re.finditer(r"r'([^']+)'", section):
    p = m.group(1)
    if len(p) >= 4 and not p.startswith('\\'):
        patterns.add(p)

# Method 2: table rows with patterns
for m in re.finditer(r'`([^`]+)`', section):
    p = m.group(1)
    if len(p) >= 4 and any(c in p for c in r'()[]{}|*+?') and re.search(r'[\u4e00-\u9fff]', p):
        patterns.add(p)

missing = []
for p in patterns:
    if p not in code and re.escape(p) not in code:
        missing.append(p)

# Filter: only real regex patterns, not descriptions
real_missing = [p for p in missing if any(c in p for c in r'()[]{}|*+?.^\\')]

print(f'Trigger patterns in framework: {len(patterns)}')
print(f'Missing from trigger_detector: {len(real_missing)}')
for p in sorted(real_missing)[:40]:
    print(f'  {p[:100]}')
