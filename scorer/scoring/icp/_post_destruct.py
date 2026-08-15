from model.card import get_trigger_condition

"""_post_destruct — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""


from model.card import (
    Card, AtomEffect, ActivationSource, ROW_MAIN, iter_effect_groups_full, meta_value,

)


def _check_post_destruct_synergy(card: Card, atom: AtomEffect) -> bool:
    """检查自毁后自身其他效果可否再利用该状态
    若有墓地效果/除外区触发等→designed_synergy
    """
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else ""
        if tc_name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_BANISHED", "ON_LEAVE_FIELD"):
            return True
        # 墓地发动效果
        if meta_value(full, 'ACTIVATION_SOURCE', None) in (ActivationSource.GY,):  # GY
            return True
    return False


# ===== P56-ARCH-3: 指名卡依赖度评估 =====

# ===== §3.4.4 P56-ARCH-3: 指名卡依赖度评估 =====
