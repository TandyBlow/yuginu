"""_trigger_heuristics — TriggerDecl 4 个文本启发式字段的解析期发射。

2026-08-15 Step A：scoring/icp/_timing.py 的四处文本正则（on_destroyed_combine_effect_battle /
float_leave_key / main_phase_scope / chain_link_above）下沉 parser，解析期算好进
TriggerDecl payload，打分端读字段替代 re.search。FLOAT 键值的概率查表留在打分端。
"""

import re

from probability_tables import FLOAT_TEXT_PATTERNS

# 与 scoring/icp/_timing.py _float_tcs 同源（两处偏离会被 refactor_equiv 捕获）
_FLOAT_TCS = frozenset({
    "ON_DESTROYED", "ON_BATTLE_DESTROYED", "ON_EFFECT_DESTROYED",
    "ON_DESTROYED_BY_OPPONENT", "ON_DESTROYED_BY_OPPONENT_EFFECT",
    "ON_DESTROYED_BY_OPPONENT_BATTLE", "ON_DESTROYED_BY_OWN",
    "ON_SENT_TO_GY", "ON_SENT_TO_GY_BY_OPPONENT", "ON_SENT_TO_GY_BY_OWN",
    "ON_LEAVE_FIELD", "ON_LEFT_FIELD_BY_OPPONENT",
    "ON_BANISHED", "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_GY",
    "ON_BANISHED_FROM_HAND_GY", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_DECK",
    "ON_TRIBUTED", "ON_RETURNED_TO_HAND", "ON_RETURNED_TO_DECK",
    "ON_USED_AS_MATERIAL",
})

_OR_DESTROYED_PAT = re.compile(r'被对方(?:的)?(?:怪兽的攻击|战斗).{0,20}或者.{0,20}的效果破坏')
_MAIN_BOTH_PAT = re.compile(r'任意.*主要阶段|双方.*主要阶段|自己[·.．]?对方.*主要阶段')
_MAIN_OPP_PAT = re.compile(r'对方.*主要阶段')
_MAIN_OWN_PAT = re.compile(r'自己.*主要阶段')
_CHAIN_PAT = re.compile(r'连锁(\d+)以上')


def apply_trigger_heuristics(eff) -> None:
    """按触发条件计算 4 个 TriggerDecl 字段进私有槽（finalize 折叠进 payload）。

    与 _timing.py 旧正则逐条对应（同一 elif 链/同一 FLOAT 命中优先级）。拼接方式按字段
    复刻打分端旧实现：OR/float 用 condition+" "+effect，main_phase/chain 用无空格拼接
    （打分端两处不一致，逐条对齐防边界漂移）。纯副作用于私有槽。
    """
    tc_name = eff._trigger_condition.name if eff._trigger_condition else ""
    full_sp = eff.condition_text + " " + eff.effect_text
    full_ns = eff.condition_text + eff.effect_text
    if tc_name == "ON_DESTROYED_BY_OPPONENT":
        eff._on_destroyed_combine_effect_battle = bool(_OR_DESTROYED_PAT.search(full_sp))
    if tc_name in _FLOAT_TCS and '才能发动' not in full_sp:
        for _pat, _float_key in FLOAT_TEXT_PATTERNS:
            if re.search(_pat, full_sp):
                eff._float_leave_key = _float_key
                break
    if tc_name == "ON_MAIN_PHASE":
        if _MAIN_BOTH_PAT.search(full_ns):
            eff._main_phase_scope = "BOTH"
        elif _MAIN_OPP_PAT.search(full_ns) and not re.search(r'自己', full_ns):
            eff._main_phase_scope = "OPPONENT"
        elif _MAIN_OWN_PAT.search(full_ns) and not re.search(r'对方|双方|任意', full_ns):
            eff._main_phase_scope = "OWN"
    if tc_name == "ON_CHAIN":
        m = _CHAIN_PAT.search(full_ns)
        eff._chain_link_above = int(m.group(1)) if m else 2
