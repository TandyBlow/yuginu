#!/usr/bin/env python3
"""Phase A 验证：标题扫描 / 交叉引用检查 / 行数对账。"""
import os, re, sys

# 排除 CHANGELOG.md：它是历史记录，其 §N.N 引用属记录当时场景，不参与完整性检查
DOCS = [f for f in os.listdir('framework') if f.endswith('.md') and f != 'CHANGELOG.md']

def scan_headings():
    """全文件范围内编号去重 + 子高于父级别检测（编号前缀扩展则级别必须加深）。
    章节号正则要求含点（3.4.5），排除 `# 1.` `# 2.` 这类列表项标题的假阳性。"""
    problems = []
    pat = re.compile(r'^(#{1,6})\s+(.*)$')
    num_pat = re.compile(r'(\d+(?:\.\d+)+(?!\d|[a-zA-Z.]))')  # 至少一个点；后随字母(如 2.4.1.5b)不算独立编号，后随 .数字 亦非独立编号(防回溯误匹配 2.4.1.5b -> 2.4.1)
    for fn in DOCS:
        seen = {}          # number -> (line, level)
        prev = None        # (level, number) 相邻标题
        for i, line in enumerate(open(os.path.join('framework', fn), encoding='utf-8')):
            m = pat.match(line)
            if not m: continue
            level, title = len(m.group(1)), m.group(2).strip()
            num = num_pat.match(title)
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

# 预存在悬空引用白名单（源文档就无目标，且 Phase A 的 Task 4-9 也不会创建目标，Phase B 处理）。
# 注意：§2.4（Task 4 新增父标题）、§5.8（Task 7 补占位）、§2.4.1.10（Task 4 改写指向）等
# 由 Phase A 修复的引用**不应**入白名单——它们会随 Task 4-9 自动解析。
# 以下为真正预存在且 Phase A 不修的目标：
#  章号类（§7/§8/§10 对应中文章号 七/八/十，无阿拉伯编号标题）
#  源文档缺失且无 Task 创建的节号（2.0.1/3.1.1/3.2.3/3.2.5/3.6/4.1.3.1/4.1.3.2/4.2.3.1/6.2.3/7.1）
#  code 内引用且源无此节的：2.4.0 / 2.4.1.11 / 5.6.2
KNOWN_DANGLING = {
    '1', '2', '3', '4', '5', '6', '7', '8', '9', '10',   # 章号（中文标题，无阿拉伯编号）
    '2.0.1', '3.1.1', '3.2.3', '3.2.5', '3.6', '4.1.3.1', '4.1.3.2',
    '4.2.3.1', '6.2.3', '7.1', '2.4.0', '2.4.1.11', '5.6.2',
}

def scan_refs():
    """grep §N.N 引用（framework 各文件 + scorer/），找悬空目标。
    标题索引覆盖 H1-H6（含 2.3.2.x 这类 H5 节号）。
    白名单 KNOWN_DANGLING 内的悬空不计为问题（预存在，Phase B 修），但仍打印供审查。"""
    headings = {}
    for fn in DOCS:
        for i, line in enumerate(open(os.path.join('framework', fn), encoding='utf-8')):
            m = re.match(r'^#{1,6}\s+(\d+(?:\.\d+)+)', line)
            if m: headings.setdefault(m.group(1), []).append(f'{fn}:{i+1}')
    dangling = []
    known = []
    for fn in DOCS:
        for i, line in enumerate(open(os.path.join('framework', fn), encoding='utf-8')):
            for ref in re.findall(r'§(\d+(?:\.\d+)*)', line):
                if ref not in headings:
                    (known if ref in KNOWN_DANGLING else dangling).append(f'{fn}:{i+1} 悬空引用 §{ref}')
    # scorer/ 的 §N.N 引用（仅报告，Phase A 允许与代码核对后判定）
    for root, _, files in os.walk('scorer'):
        if '__pycache__' in root: continue
        for fn in files:
            if not fn.endswith('.py'): continue
            p = os.path.join(root, fn)
            for i, line in enumerate(open(p, encoding='utf-8', errors='replace')):
                for ref in re.findall(r'§(\d+(?:\.\d+)*)', line):
                    if ref not in headings:
                        (known if ref in KNOWN_DANGLING else dangling).append(f'{p}:{i+1} 悬空引用 §{ref} (code)')
    return dangling, headings, known

def count_lines():
    total = 0
    for fn in DOCS:
        total += sum(1 for _ in open(os.path.join('framework', fn), encoding='utf-8'))
    return total

if __name__ == '__main__':
    probs = scan_headings()
    print('重复编号:', probs if probs else '无')
    dangle, h, known = scan_refs()
    print('悬空引用(非白名单):', dangle if dangle else '无')
    if known:
        print(f'已知悬空引用白名单命中 {len(known)} 处（Phase B 修）:')
        for k in known[:20]:
            print('  ', k)
    print('framework 总行数:', count_lines())
    sys.exit(1 if (probs or dangle) else 0)
