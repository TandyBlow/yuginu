"""_effect_icp_cond — 条件因子：读 TRIGGER 原子 payload 的四个条件轴。

条件因子 = 事件值 × 约束值 × 玩家侧值 × Σ(卡型项.value) × Σ(内容项.value)。
值全部由 parser 附到原子 payload（_condition_values 表）；无触发原子→1.0；缺轴不乘。
"""


def _condition_factor(trigger_atom) -> float:
    """读 TRIGGER 原子的 TriggerDecl payload，算条件因子。"""
    decl = trigger_atom.declaration_payload
    if decl is None:
        return 1.0
    f = 1.0
    # 事件轴
    f *= getattr(decl, 'event_value', 1.0)
    # 约束轴（有约束才乘）
    if getattr(decl, 'trigger_constraint', None) is not None:
        f *= getattr(decl, 'constraint_value', 1.0)
    # 卡型轴（有枚举才乘；无枚举=该轴中性，不归零）
    rt = getattr(decl, 'response_target_types', None) or []
    if rt:
        f *= sum(e.get('value', 0.5) if isinstance(e, dict) else 0.5 for e in rt)
    # 内容轴
    cf = getattr(decl, 'content_filters', None) or []
    if cf:
        f *= sum(e.get('value', 0.5) if isinstance(e, dict) else 0.5 for e in cf)
    # 玩家侧轴
    f *= getattr(decl, 'player_value', 1.0)
    return f
