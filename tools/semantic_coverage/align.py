# -*- coding: utf-8 -*-
"""align — 组×段的单调 DP 最优对齐。

规则：
- 组可配段（+相似度）、配前导（声明层，+相似度）、或跳过（−PEN 惩罚）；段同样有跳过惩罚。
- 未配惩罚 PEN=0.5：防止短注记组与频率前导的高相似"抢走"真段配对
  （工具盲区之一：无惩罚时 365 张卡的真段被留空，虚报"段无组"）。
- 卡分 = 配到正文的实体组里最差一对；纯括号注记组（THIN）、配前导的组不计入卡分。
"""
import re

from .render import THIN_RE

PEN = 0.5


def dp_align(sims_gxseg, pre_sim):
    """sims_gxseg: (n组, n段) 相似度矩阵；pre_sim: (n组,) 与前导的相似度或 None。
    返回 (matched, n_unmatched_groups, n_unmatched_segments)。
    matched: [(组下标, 段下标|-1=前导, 相似度)]，按组序升序。"""
    ng, ns = sims_gxseg.shape
    dp = [[0.0] * (ns + 1) for _ in range(ng + 1)]
    bk = [[None] * (ns + 1) for _ in range(ng + 1)]
    for i in range(ng + 1):
        for j in range(ns + 1):
            if i == 0 and j == 0:
                continue
            cands = []
            if i > 0:
                cands.append((dp[i - 1][j] - PEN, 'skip_g'))
            if j > 0:
                cands.append((dp[i][j - 1] - PEN, 'skip_s'))
            if i > 0 and j > 0:
                cands.append((dp[i - 1][j - 1] + sims_gxseg[i - 1][j - 1], 'pair'))
            if i > 0 and pre_sim is not None:
                cands.append((dp[i - 1][j] + pre_sim[i - 1], 'pair_pre'))
            best = max(cands)
            dp[i][j] = best[0]
            bk[i][j] = best[1]
    matched = []
    i, j = ng, ns
    while i > 0 or j > 0:
        a = bk[i][j]
        if a == 'pair':
            matched.append((i - 1, j - 1, float(sims_gxseg[i - 1][j - 1])))
            i -= 1
            j -= 1
        elif a == 'pair_pre':
            matched.append((i - 1, -1, float(pre_sim[i - 1])))
            i -= 1
        elif a == 'skip_g':
            i -= 1
        else:
            j -= 1
    matched.reverse()
    n_un_g = ng - len(matched)
    n_un_s = ns - sum(1 for m in matched if m[1] >= 0)
    return matched, n_un_g, n_un_s


def card_score(matched, groups, segs, pre):
    """(卡分, 最差组文本, 最差段文本, 薄组数, 配前导组数)。
    纯注记薄组与配前导的组不进卡分——它们是单独信号，不是低分证据。"""
    n_pre = sum(1 for m in matched if m[1] == -1)
    n_thin = sum(1 for m in matched if THIN_RE.match(groups[m[0]]))
    solid = [m for m in matched if m[1] >= 0 and not THIN_RE.match(groups[m[0]])]
    pool = solid or matched
    score = min(m[2] for m in pool) if pool else 0.0
    worst_g = worst_s = ''
    if solid:
        wm = min(solid, key=lambda m: m[2])
        worst_g = groups[wm[0]]
        worst_s = segs[wm[1]] if 0 <= wm[1] < len(segs) else pre
    return score, worst_g, worst_s, n_thin, n_pre
