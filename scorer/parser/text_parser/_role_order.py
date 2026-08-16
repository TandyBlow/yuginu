"""_role_order — 效果原子按文本序语义角色重排（2026-08-16 设计）。

角色顺序 = 阅读顺序：0频率 → 1条件 → 2时机 → 3代价 → 4选发/必发 → 5入连锁 → 6动作 → 7派生属性。
稳定排序：同角色内保持原发射顺序。seq 重标为效果内全局文本序位置（原 seq 是元数据/动作两段各自 0 起，
无全局意义；重排后 seq=文本序下标，可直接还原效果阅读顺序）。

打分零影响：全部消费端按类型读（meta_value/find_atom/get_trigger_atom/iter_effect_groups 均 find-by-type），
不依赖位置；refactor_equiv 验证。
"""

_ROLE_PRIORITY = {
    'FREQUENCY_RESTRICTION': 0,   # 频率句（卡名/效果 1回合1次）
    'TIMING_WORD': 2,             # 时机词（时/场合/之际）
    'COSTS': 3,                   # 代价（含对象/scope）
    'MANDATORY': 4,               # 选发/必发
    'CHAIN': 5,                   # 是否入连锁
}


def role_priority(a) -> int:
    """返回原子的语义角色优先级（0-7）。"""
    t = a.type
    if t.startswith('TRIGGER'):
        return 1  # 条件（触发）
    p = _ROLE_PRIORITY.get(t)
    if p is not None:
        return p
    if a.is_meta:
        return 7  # 派生属性尾块（SPELL_SPEED/TARGETS_HOW/ACTIVATION_SOURCE/语义原子…）
    return 6      # 动作原子（DRAW/SEARCH/DESTROY/NEGATE/LOCK…）


def order_effect_atoms(atoms):
    """按文本序语义角色稳定重排，重标 seq 为效果内全局文本序位置。"""
    ordered = sorted(atoms, key=role_priority)
    for i, a in enumerate(ordered):
        a.seq = i
    return ordered
