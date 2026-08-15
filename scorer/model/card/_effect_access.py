"""_effect_access — 消费方统一访问契约：效果组（EffectMeta + 原子列表）遍历。

去 Effect 包装后的统一入口。ceffects 行 = 平铺 AtomEffect，每效果组以 EFFECT_HEAD 原子
开头（payload=EffectMeta 结构体），其后依次为：元数据原子（效果级语义，is_meta）+ 粒度原子，
effect_id 归组。本模块按 EFFECT_HEAD 切分供给效果组。消费方禁止直接遍历 ceffects 行。
"""

# 效果级元数据原子类型（parser/_metadata_atoms.py 发出；iter_effect_groups 从动作视图排除，
# 消费方经 iter_effect_groups_full / find_atom 读取）
_METADATA_TYPES = frozenset({
    'MANDATORY', 'SPELL_SPEED', 'QUICK_EFFECT', 'TIMING_WORD', 'TARGETS_HOW', 'ONE_TIME_USE',
    'TRIGGERED_PASSIVE', 'ACTIVATION_SOURCE', 'PASSIVE_ZONE', 'NEGATION_IMMUNE', 'SELF_LOCK',
    'SUMMON_ORIGIN_REQUIREMENT', 'SUMMON_MATERIAL_CONDITION', 'CONDITIONAL_AMPLIFICATION',
    'CONDITIONAL_ENHANCEMENT', 'AGGREGATION_MODE', 'CONDITIONAL_EFFECT_GRANT', 'NO_SEQUENTIAL_DISCOUNT',
    'ISD_MODIFIER', 'CONDITIONAL_GROUPS', 'ACTIVATION_STATE_CONDITION', 'OPTIONAL_ALT_COST',
    'CONDITIONAL_CHOICE_UPGRADE', 'CONDITION_CLASS', 'COSTS',
    # Step A-5: 文本启发式语义原子
    'RITUAL_MATERIAL_SOURCE_RESTRICTION', 'SELF_ATTACK_BLOCKED', 'ACTIVATION_BLOCKED',
    'SELF_EXILE_END_PHASE', 'SELF_RETURN_HAND_END_PHASE', 'SYMMETRIC_EFFECT',
    'FIELD_COUNT_CONDITION', 'GY_BANISH_IMMUNE', 'SELF_REFERENCE', 'FROM_HAND_ACTIVATION', 'ADDITIONAL_NORMAL_SUMMON_GRANT',
    'MENTIONS_CARD_NAME', 'IMPLICIT_ZONE_OPERATION',
    # 4b-8: GY 目标守卫（效果条件/cdesc 提及墓地有卡；_cond_table TARGETS_HOW 循环 continue）
    'GY_CONTENT_MENTION',
    # 4b-14/16: syn 批（handtrap 从手卡提及 / OPPONENT_TURN 对方回合提及）
    'FROM_HAND_MENTION', 'OPPONENT_TURN_MENTION',
    # 4b-18/19: isd 批（union 装备能力 / 指示物 ATK）
    'SELF_EQUIP_ABILITY', 'COUNTER_ATK_SCALING',
    # 4b-21+: mat 批（墓地针对/抽特召手坑/对方目标/墓地涉入/连接条件保护/条件保护脆弱性）
    'GY_HATE', 'DRAW_ON_SS_HANDTRAP', 'TARGETS_OPPONENT', 'GY_INVOLVED',
    'LINK_CONDITIONED_PROTECTION', 'CONDITIONAL_PROTECTION',
    # 4b-22: acc 跨卡（融合提及）
    'FUSION_ENABLER',
    # 4b-23: isd 批2（条件性通召豁免的场上条件分类）
    'CONDITIONAL_NSM',
    # 阶段5 切片3: mat vul_phaseC2 手牌破坏威胁 / 魔陷去除提及（原文读语义化）
    'OPPONENT_HAND_DISRUPTION', 'SPELL_TRAP_REMOVAL',
    # 阶段5 切片3: INHERENT_SUMMON 召唤规则原文（_summon_rule cost 正则用；COSTS 不发射的过渡原子）
    'INHERENT_SUMMON_COST_TEXT',
})

_EFFECT_HEAD = "EFFECT_HEAD"


def iter_effect_groups(card, row_idx):
    """按效果组遍历：yield (EffectMeta, 动作原子列表)。row_idx 为 ROW_MAIN/ROW_PENDULUM/ROW_DECLARATION。

    以 EFFECT_HEAD 原子为组边界切分：head 的 payload 即组元数据；动作原子不含 head 与
    元数据原子（元数据经 iter_effect_groups_full / find_atom 读取）。无 head 的行不 yield。
    """
    for meta, full, action in iter_effect_groups_full(card, row_idx):
        yield meta, action


def iter_effect_groups_full(card, row_idx):
    """按效果组遍历（完整视图）：yield (EffectMeta, 全原子列表, 动作原子列表)。

    全原子列表含 head 外的元数据原子（供 find_atom 读取效果级语义）；动作原子为
    排除元数据后的粒度原子（评分动作流）。2026-08-15 完整语义模型过渡期接口。
    """
    row = card.ceffects[row_idx]
    meta = None
    start = 0
    for i, a in enumerate(row):
        if a.type == _EFFECT_HEAD:
            if meta is not None:
                yield meta, row[start:i], _action_only(row[start:i])
            meta = a.declaration_payload
            start = i + 1
    if meta is None and row:
        raise AssertionError(f'row {row_idx}: 平铺行有原子但无 EFFECT_HEAD 组头')
    if meta is not None:
        yield meta, row[start:], _action_only(row[start:])


def _action_only(atoms):
    return [a for a in atoms if a.type not in _METADATA_TYPES]


def find_atom(atoms, type_):
    """在（full 视图的）组原子列表找指定类型元数据原子；未命中返回 None。"""
    for a in atoms:
        if a.type == type_:
            return a
    return None


def meta_value(full, type_, default=None):
    """读元数据原子 payload；原子未命中返回 default。打分只从原子入手的主读法。"""
    a = find_atom(full, type_)
    return a.declaration_payload if a is not None else default


def group_metadata(atoms):
    """从（full 视图的）组原子列表取出全部元数据原子。"""
    return [a for a in atoms if a.type in _METADATA_TYPES]


def effect_heads(card, row_idx):
    """该行全部 EFFECT_HEAD payload（效果组元数据），顺序即效果组顺序。"""
    return [a.declaration_payload for a in card.ceffects[row_idx] if a.type == _EFFECT_HEAD]


def all_atoms(card, row_idx):
    """行内全部动作原子（平铺，跨效果组；不含 EFFECT_HEAD 与元数据原子）。"""
    for _, _, action in iter_effect_groups_full(card, row_idx):
        yield from action


def meta_rows(card):
    """全部效果组元数据（3 行，与 ceffects 行对齐）。"""
    return [effect_heads(card, i) for i in range(3)]
