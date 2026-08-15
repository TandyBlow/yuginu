"""_target_selection — 对方自选目标检测（TARGET_SELECTION 原子字段发射）。

2026-08-15 Step A：scoring/icp/_effect_icp_mult_helpers.py 的 opponent_self_select
四模式文本正则下沉 parser，解析期算好进原子 target_selection 字段
（"OPPONENT_CHOOSES"），打分端读字段替代 all_text 正则。区域/强制细分（zones/
is_mandatory）留打分端（4b 迁）。模式与 scoring/icp/_constants.py 同源（偏离被
refactor_equiv 捕获）。
"""

import re

_OPP_SELF_SELECT_PATTERNS = [
    r'对方(?:必须)?从(?:自身|自己)的',   # "对方必须从自身的手卡·额外卡组·场上·墓地"
    r'对方(?:必须)?选',               # "对方选X张卡除外"
    r'由对方(?:选择|挑选)',            # "由对方选择X张卡除外"
    r'对方(?:把|将).{0,10}自身选',     # 变体
]


def apply_target_selection(eff) -> None:
    """对方自选检测：命中任一模式 → 效果全部动作原子 target_selection='OPPONENT_CHOOSES'。

    all_text = condition_text + effect_text（与打分端旧拼接一致，无空格）。
    纯副作用于 eff.atoms。
    """
    all_text = eff.condition_text + eff.effect_text
    if any(re.search(pat, all_text) for pat in _OPP_SELF_SELECT_PATTERNS):
        for a in eff.atoms:
            a.target_selection = "OPPONENT_CHOOSES"
