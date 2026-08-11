#!/usr/bin/env python3
"""_verify_2d.py — ceffects 2D 迁移完备性检查（C 阶段后运行）

检查 scorer/ 内：
  A. 残留 .pendulum_effects（字段已删，任何残留都会 AttributeError）
  B. .ceffects 未被 [ROW_*]/[0]/[1]/[2] 索引（未迁移的裸引用）
  C. 残留 .effects（旧动态属性，2D 后无意义）
排除: model/parser/database 已按设计处理，.bak / __pycache__ / 测试
"""
import os, re, sys, io

ROOT = os.path.dirname(os.path.abspath(__file__))
SCORER = os.path.join(ROOT, 'scorer')

# 已知豁免：这些文件的 .ceffects 是合法的 2D 形式（[ROW_*] 或 [0]/[1]/[2]）
# 无需豁免列表 —— 检查规则直接用正则区分

def walk_py(base):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ('__pycache__',)]
        for f in files:
            if f.endswith('.py') and not f.endswith('.bak.py'):
                yield os.path.join(root, f)

issues = {'pendulum_effects': [], 'bare_ceffects': [], 'old_effects': []}

for path in walk_py(SCORER):
    rel = os.path.relpath(path, ROOT)
    # 设计上已处理的目录
    if rel.startswith(('scorer/model/', 'scorer/parser/', 'scorer/database/')):
        continue
    src = io.open(path, encoding='utf-8', errors='replace').read()
    lines = src.split('\n')

    # A. pendulum_effects 残留
    for i, ln in enumerate(lines, 1):
        if re.search(r'\.pendulum_effects\b', ln):
            issues['pendulum_effects'].append((rel, i, ln.strip()[:100]))

    # B. 裸 .ceffects（未被 [ROW_ 或 [数字] 索引）
    #    匹配 `.ceffects` 后跟的字符：若是 `[` 且内容为 ROW_*/0/1/2 则合法，否则裸引用
    for i, ln in enumerate(lines, 1):
        for m in re.finditer(r'\.ceffects\b(?![\[\]\w])', ln):
            # 向后看是否紧跟 [ROW_ 或 [数字]
            rest = ln[m.end():]
            if rest.startswith('['):
                # 已经是 2D 索引形式，合法
                continue
            issues['bare_ceffects'].append((rel, i, ln.strip()[:100]))
        # 另一种：`.ceffects` 后跟 `[` 但不是 ROW_/数字（如 .ceffects[foo]）
        for m in re.finditer(r'\.ceffects\[(?!ROW_|0\]|1\]|2\])', ln):
            issues['bare_ceffects'].append((rel, i, ln.strip()[:100]))

    # C. 旧 .effects（非 .ceffects / .pendulum_effects 的 .effects 属性访问）
    for i, ln in enumerate(lines, 1):
        # 匹配 <var>.effects 但不匹配 .ceffects / .pendulum_effects
        for m in re.finditer(r'\.(?!ceffects|pendulum_effects)[A-Za-z_]\w*\.effects\b', ln):
            issues['old_effects'].append((rel, i, ln.strip()[:100]))

print('=' * 70)
ok = True
for key, label in [
    ('pendulum_effects', 'A. 残留 .pendulum_effects (字段已删)'),
    ('bare_ceffects', 'B. 裸 .ceffects 未迁移'),
    ('old_effects', 'C. 残留旧 .effects'),
]:
    items = issues[key]
    print(f'\n{label}: {len(items)}')
    for rel, i, ln in items[:30]:
        print(f'  {rel}:{i}: {ln}')
    if items:
        ok = False

print()
print('RESULT:', 'PASS — 无残留' if ok else f'FAIL — {sum(len(v) for v in issues.values())} 处残留')
sys.exit(0 if ok else 1)
