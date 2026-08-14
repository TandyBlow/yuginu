import re

text = '1回合1次，对方把怪兽的效果在场上发动时（伤害步骤除外）：可以从自己卡组上面把5张卡翻开，那之后，翻到「GMX」卡的场合，那个发动的效果无效，翻开的卡用喜欢的顺序回到卡组上面或下面。'
print(f'Text length: {len(text)}')

# The freq regex (current)
freq = re.compile(
    r'^[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?(?:1回合|只能|最多|各能)'
    r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?(?:使用|发动|特殊召唤|有)'
    r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?[。]?\s*$', re.MULTILINE)
m = freq.search(text)
if m:
    matched = m.group(0)
    print(f'freq MATCHED (BUG): {len(matched)} chars consumed')
    print(f'  First 80: {repr(matched[:80])}')
    print(f'  Last 80:  {repr(matched[-80:])}')
else:
    print('freq did NOT match')

# freq with negative lookahead for 「
freq_fixed = re.compile(
    r'^(?!.*[「])'
    r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?(?:1回合|只能|最多|各能)'
    r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?(?:使用|发动|特殊召唤|有)'
    r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?[。]?\s*$', re.MULTILINE)
m2 = freq_fixed.search(text)
if m2:
    print('freq_fixed STILL matched (BAD)')
else:
    print('freq_fixed correctly did NOT match')

# Verify freq_fixed still matches real frequency lines
test_cases = [
    '这个卡名的效果1回合只能使用1次。',
    '这个卡名的卡在1回合只能发动1张。',
    '1回合只能使用1次。',
    '这个卡名的①②的效果1回合各能使用1次。',
    '1回合1次，',
]
all_ok = True
for t in test_cases:
    m3 = freq_fixed.search(t)
    if m3:
        print(f'  OK: matched: {repr(t)}')
    else:
        print(f'  FAIL: missed: {repr(t)}')
        all_ok = False

print(f'\nAll tests passed: {all_ok}')
