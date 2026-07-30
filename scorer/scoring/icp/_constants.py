"""_constants — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import Dict, List



TRIGGER_SOURCE_SELF_EXCLUDED_MULTIPLIER = 0.92

# 原子目标层面self_excluded（影响quality_multiplier）


TARGET_SCOPE_SELF_EXCLUDED_MULTIPLIER = 0.92


# ===== P44-GAP-3A: opponent_self_select_patterns 对方自选去除匹配模式 =====


opponent_self_select_patterns = [
    r'对方(?:必须)?从(?:自身|自己)的',   # "对方必须从自身的手卡·额外卡组·场上·墓地"
    r'对方(?:必须)?选',               # "对方选X张卡除外"
    r'由对方(?:选择|挑选)',            # "由对方选择X张卡除外"
    r'对方(?:把|将).{0,10}自身选',     # 变体
]


_COST_EVENT_TO_COMMON_TRIGGERS: Dict[str, List[str]] = {
    "SEND_TO_GY": ["ON_SENT_TO_GY", "ON_SENT_TO_GY_BY_OWN", "ON_DESTROYED"],
    "DESTROY": ["ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_DESTROYED_BY_OWN"],
    "TRIBUTE": ["ON_TRIBUTED"],
    "BANISH": ["ON_BANISHED", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_GY", "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_DECK"],
    "DISCARD": ["ON_DISCARD"],
    "DETACH_XYZ_MATERIAL": ["ON_DETACHED_AS_XYZ_MATERIAL"],
    "RETURN_TO_HAND": ["ON_RETURNED_TO_HAND"],
    "RETURN_TO_DECK": ["ON_RETURNED_TO_DECK"],
}
