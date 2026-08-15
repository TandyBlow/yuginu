from model.card import get_trigger_condition

"""_meta_reachability — 由 _meta_value.py 二次拆出"""

from database.card_db import TYPE_MONSTER
from typing import List

from model.card import (
    Card, TriggerCondition, ScopeCondition, meta_value,

)



def effect_can_be_useful_in_opponent_turn(full) -> bool:
    """判断效果在对方回合是否有用（§2.3.2.2规范）

    - 触发效果(ON_*)→在对方回合触发时天然有用（阻抗/干扰）
    - IGNITION效果→对方回合无用（只能在己方主要阶段发动）
    - CONDITIONAL_IGNITION_FROM_GY→升级SS2后在对方回合极其有用（墓地阻抗）
    """
    tc = get_trigger_condition(full)
    tc_name = tc.name if hasattr(tc, 'name') else str(tc)

    # 触发效果被动反应，天然在对方回合有用
    if tc_name.startswith('ON_'):
        return True

    # 起动效果→升级SS2后成为Quick Effect阻抗（§2.3.2.2规范）
    # 包含：墓地/除外/手卡的起动效果——SS2后在对方回合极有用
    if tc in (TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
              TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
              TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
              TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
              TriggerCondition.IGNITION_FROM_HAND):
        return True

    # 标准起动效果——只能在己方主要阶段发动
    if tc in (TriggerCondition.IGNITION,
              TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
              TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE):
        return False

    # PASSIVE/AUTO——持续适用，自然有用
    # 2026-08-13 迁移：删 SUMMON_RULE（已为 ceffects[0] 声明原子，不进 row1）。
    if tc in (TriggerCondition.RITUAL_CONDITION,
              TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE,
              TriggerCondition.PASSIVE_META_GRANT,
              TriggerCondition.PENDULUM_SCALE_PASSIVE,
              TriggerCondition.FIELD_ARCHETYPE_LIMIT,
              TriggerCondition.PASSIVE_CONDITIONAL_SELF_DESTROY,
              TriggerCondition.AUTO_APPLY_ON_SUMMON,
              TriggerCondition.INHERENT_SUMMON):
        return True

    # SS2/Quick效果天然对方回合可用
    if meta_value(full, 'SPELL_SPEED', 1) >= 2:
        return True

    return False


def calculate_reachability(C: Card, X: Card, affected_scope: List[ScopeCondition]) -> float:
    """计算卡X被C的元效果覆盖到的概率（§2.3.2.2规范）

    - 若affected_scope含FIELD→需要X在场上，reachability = X.ISD / 10.0
    - 若affected_scope含GY→需要X在墓地，使用墓地到达率
    - 考虑X的ISD（能否实际出场/进墓）
    """
    has_field_loc = any(
        sc.scope_type == "LOCATION" and sc.value in ("FIELD", "MONSTER_ZONE", "SPELL_TRAP_ZONE")
        for sc in affected_scope
    )
    has_gy_loc = any(
        sc.scope_type == "LOCATION" and sc.value == "GY"
        for sc in affected_scope
    )

    if has_field_loc:
        # 场上reachability：X越易出场越高
        atk = X.catk or 1500
        level = X.clevel or 4
        isd_est = min(10.0, 3.0 + atk / 500.0 + level / 2.0)
        return isd_est / 10.0
    elif has_gy_loc:
        # 墓地reachability：怪兽卡更容易进墓
        if X.ctype & TYPE_MONSTER:
            return 0.65
        else:
            return 0.30
    else:
        return 0.50
