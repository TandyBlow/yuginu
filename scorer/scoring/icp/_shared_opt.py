"""_shared_opt — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)。

原模块含共享 OPT 聚合（_shared_opt_adjustment 等），SYN 瘦身后无调用方；
仅保留被 _body_stats.py:157 调用的 _detect_stat_replacement。
"""

from model.card import (
    Card, ROW_MAIN,
    iter_effect_groups,
)


def _detect_stat_replacement(card: Card) -> bool:
    """检测身板替代范式：同一Effect同时含ATK_BECOME和DEF_BECOME
    此Effect本质上重写了卡的身板数据，应替代而非叠加BATTLE_STAT_VALUE
    """
    for _, atoms in iter_effect_groups(card, ROW_MAIN):
        has_atk_become = any(a.type == "ATK_BECOME" for a in atoms)
        has_def_become = any(a.type == "DEF_BECOME" for a in atoms)
        if has_atk_become and has_def_become:
            return True
    return False
