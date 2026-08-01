#!/usr/bin/env python3
"""Phase A 验证：标题扫描 / 交叉引用检查 / 行数对账。"""
import os, re, sys

DOCS = [f for f in os.listdir('framework') if f.endswith('.md')]

def scan_headings():
    """全文件范围内编号去重 + 子高于父级别检测（编号前缀扩展则级别必须加深）。"""
    problems = []
    pat = re.compile(r'^(#{1,6})\s+(.*)$')
    for fn in DOCS:
        seen = {}          # number -> (line, level)
        prev = None        # (level, number) 相邻标题
        for i, line in enumerate(open(os.path.join('framework', fn), encoding='utf-8')):
            m = pat.match(line)
            if not m: continue
            level, title = len(m.group(1)), m.group(2).strip()
            num = re.match(r'(\d+(?:\.\d+)*)', title)
            if num:
                n = num.group(1)
                if n in seen:
                    problems.append(f'{fn}:{i+1} 重复编号 {n}（首次 {seen[n]}）: {title}')
                seen[n] = (i + 1, level)
                # 子高于父：n 是紧邻标题编号的直接扩展（如 4.1.2.1 扩展 4.1.2），则级别必须加深
                if prev and prev[1] and n.startswith(prev[1] + '.') and level <= prev[0]:
                    problems.append(f'{fn}:{i+1} 子高于父 {n}(H{level}) 紧邻 {prev[1]}(H{prev[0]}): {title}')
                prev = (level, n)
    return problems

def scan_refs():
    """grep §N.N 引用（framework 各文件 + scorer/），找悬空目标。"""
    headings = {}
    for fn in DOCS:
        for i, line in enumerate(open(os.path.join('framework', fn), encoding='utf-8')):
            m = re.match(r'^#{2,4}\s+(\d+(?:\.\d+)*)', line)
            if m: headings.setdefault(m.group(1), []).append(f'{fn}:{i+1}')
    dangling = []
    for fn in DOCS:
        for i, line in enumerate(open(os.path.join('framework', fn), encoding='utf-8')):
            for ref in re.findall(r'§(\d+(?:\.\d+)*)', line):
                if ref not in headings:
                    dangling.append(f'{fn}:{i+1} 悬空引用 §{ref}')
    # scorer/ 的 §N.N 引用（仅报告，Phase A 允许与代码核对后判定）
    for root, _, files in os.walk('scorer'):
        if '__pycache__' in root: continue
        for fn in files:
            if not fn.endswith('.py'): continue
            p = os.path.join(root, fn)
            for i, line in enumerate(open(p, encoding='utf-8', errors='replace')):
                for ref in re.findall(r'§(\d+(?:\.\d+)*)', line):
                    if ref not in headings:
                        dangling.append(f'{p}:{i+1} 悬空引用 §{ref} (code)')
    return dangling, headings

def count_lines():
    total = 0
    for fn in DOCS:
        total += sum(1 for _ in open(os.path.join('framework', fn), encoding='utf-8'))
    return total

if __name__ == '__main__':
    probs = scan_headings()
    print('重复编号:', probs if probs else '无')
    dangle, h = scan_refs()
    print('悬空引用:', dangle if dangle else '无')
    print('framework 总行数:', count_lines())
    sys.exit(1 if (probs or dangle) else 0)
