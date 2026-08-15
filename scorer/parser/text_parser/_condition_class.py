"""_condition_class — 发动条件六档分类（COND→timing 折扣的语义发射前置）。

2026-08-15 Step A：把 _effect_icp_mult_helpers.py:41 的六档条件文本正则搬到 parser 侧，
解析期算好 class+penalty，打分端经 CONDITION_CLASS 原子读（禁读原文）。
"""

import re

# 六档条件分类（与打分端旧实现逐条对应；顺序=优先级，elif 链先命中先得）
_FIELD_EMPTY_PAT = re.compile(r'自己场上没有怪兽存在的场合才能发动')
_OPP_MONSTER_EMPTY_PAT = re.compile(r'对方场上有怪兽存在[，,].{0,10}自己场上没有怪兽存在的场合')
_ARCHETYPE_ON_FIELD_PAT = re.compile(r'自己场上有「[^」]+」怪兽存在的场合才能发动')
_ARCHETYPE_IN_GY_PAT = re.compile(r'自己墓地有「[^」]+」')
_HAND_EMPTY_PAT = re.compile(r'自己手卡[是]?0张的场合才能发动')
_LP_LOW_PAT = re.compile(r'自己基本分[是]?1000以下的场合才能发动')


def classify_condition_class(condition_text: str):
    """六档条件分类 + 惩罚估计（同一 elif 链，先命中先得）。

    返回 {"kind": <CLASS>, "penalty": <float>}；condition_text 为空 → None（不发原子）。
    OTHER 档 penalty = -len/80（旧 else 分支）。kind 取值：
    FIELD_EMPTY / OPPONENT_MONSTER_ON_FIELD / ARCHETYPE_ON_FIELD / ARCHETYPE_IN_GY /
    HAND_EMPTY / LP_LOW / OTHER。
    """
    if not condition_text:
        return None
    if _FIELD_EMPTY_PAT.search(condition_text):
        return {"kind": "FIELD_EMPTY", "penalty": -1.0}
    if _OPP_MONSTER_EMPTY_PAT.search(condition_text):
        return {"kind": "OPPONENT_MONSTER_ON_FIELD", "penalty": -1.5}
    if _ARCHETYPE_ON_FIELD_PAT.search(condition_text):
        return {"kind": "ARCHETYPE_ON_FIELD", "penalty": -2.0}
    if _ARCHETYPE_IN_GY_PAT.search(condition_text):
        return {"kind": "ARCHETYPE_IN_GY", "penalty": -2.4}
    if _HAND_EMPTY_PAT.search(condition_text):
        return {"kind": "HAND_EMPTY", "penalty": -3.0}
    if _LP_LOW_PAT.search(condition_text):
        return {"kind": "LP_LOW", "penalty": -3.0}
    return {"kind": "OTHER", "penalty": min(0.0, -len(condition_text) / 80.0)}
