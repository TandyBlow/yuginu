#!/usr/bin/env python3
"""Phase A: 机械拆分 ygo_card_scoring_framework.md → framework/*.md
纯搬移，不改数值。用法: python refactor_tools/split_framework.py [--only NAME]
行号基于拆分前原文档（16997 行）。"""
import os, sys, re

SRC = 'ygo_card_scoring_framework.md'
OUTDIR = 'framework'
DOC_LINES = open(SRC, encoding='utf-8').read().split('\n')  # 0-indexed; 行号=idx+1

# 主干范围 (start, end) 1-indexed inclusive
MAIN_RANGES = {
    'README.md':    [(503, 540)],
    'parser.md':    [(541, 2903), (14045, 14751)],
    'icp.md':       [(2904, 7945)],
    'acc.md':       [(7946, 10284), (13760, 13899)],   # +§9.5 卡组建设约束
    'syn.md':       [(10285, 12159)],
    'mat.md':       [(12160, 13222)],
    'eff.md':       [(13223, 13536)],
    'combo.md':     [(13537, 13681), (13958, 14044)],
    'edge-cases.md':[(13682, 13759), (13900, 13957)],  # §九 排除 9.5
}

# 补充附录起始行 → 归属文件（补充内容并入维度文件，保留"原补充N"标题）
# 补充25 结束=16997（EOF）。CHANGELOG.md 与"总结：修复项清单"由 Task 2 处理，本脚本不涉。
SUMMARY_START = 16447   # "总结：修复项清单"起点：supp_block 结束边界，防止总结块落入补充16
APPENDIX_INTRO = (14752, 14756)  # "## 补充附录"标题+3行intro：不属任何补充，归 database.md 引子
SUPP_STARTS = {1:14757, 2:15009, 3:15110, 4:15392, 5:15488, 6:15590, 7:15638,
               8:15710, 9:15789, 10:15874, 11:16022, 12:16099, 13:16139,
               14:16157, 15:16245, 16:16359, 17:16479, 18:16531, 19:16598,
               20:16632, 21:16685, 22:16745, 23:16816, 24:16866, 25:16934}
SUPP_ROUTE = {
    1: 'database.md', 2: 'constants.md', 3: 'combo.md', 4: 'README.md',
    5: 'constants.md', 6: 'acc.md', 7: 'syn.md', 8: 'parser.md',
    9: 'parser.md', 10: 'parser.md', 11: 'icp.md', 12: 'constants.md',
    13: 'constants.md', 14: 'constants.md', 15: 'combo.md', 16: 'acc.md',
    17: 'parser.md', 18: 'parser.md', 19: 'parser.md', 20: 'parser.md',
    21: 'parser.md', 22: 'parser.md', 23: 'parser.md', 24: 'icp.md',
    25: 'parser.md',
}

def supp_block(n):
    start = SUPP_STARTS[n]
    # 注意：SUMMARY_START(16447) 必须参与排序，否则被排在 16934 后、对补充16 失去截断作用
    ends = sorted(list(SUPP_STARTS.values()) + [SUMMARY_START, len(DOC_LINES) + 1])
    end = next(e for e in ends if e > start) - 1
    return '\n'.join(DOC_LINES[start-1:end])

def emit(fname):
    parts = [f'# {fname}（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）',
             '', '> 来源：原文档对应章节。编号修复见各 Task。', '']
    total = 0
    for s, e in MAIN_RANGES.get(fname, []):
        seg = '\n'.join(DOC_LINES[s-1:e])
        parts.append(seg); parts.append(''); total += (e - s + 1)
    if fname == 'database.md':
        s, e = APPENDIX_INTRO
        parts.append('\n'.join(DOC_LINES[s-1:e])); parts.append(''); total += (e - s + 1)
    for n, target in sorted(SUPP_ROUTE.items()):
        if target == fname:
            parts.append(supp_block(n)); parts.append(''); total += len(supp_block(n).split('\n'))
    os.makedirs(OUTDIR, exist_ok=True)
    with open(os.path.join(OUTDIR, fname), 'w', encoding='utf-8') as f:
        f.write('\n'.join(parts))
    return total

if __name__ == '__main__':
    only = None
    if '--only' in sys.argv:
        only = sys.argv[sys.argv.index('--only') + 1]
    files = [only] if only else sorted(set(MAIN_RANGES) | set(SUPP_ROUTE.values()))
    totals = {}
    for f in files:
        if f:
            totals[f] = emit(f)
            print(f'wrote {OUTDIR}/{f}: {totals[f]} lines')
    if not only:
        body = sum(e - s + 1 for r in MAIN_RANGES.values() for s, e in r)
        supp = sum(len(supp_block(n).split('\n')) for n in SUPP_STARTS)
        print(f'expected body={body} supp={supp} total≈{body + supp} (每文件头 3 行另计)')
        print('wrote lines:', sum(totals.values()))
