"""_data_c — 由 atom_catalog.py 拆出"""


from ._spec import AtomSpec

_CATALOG_C: dict[str, AtomSpec] = {
    # ── 战斗 ──
    "MULTI_ATTACK":             AtomSpec("MULTI_ATTACK", 1.5, "battle", []),
    "EXTRA_ATTACK":             AtomSpec("EXTRA_ATTACK", 1.5, "battle", []),
    "DIRECT_ATTACK":            AtomSpec("DIRECT_ATTACK", 1.0, "battle", []),
    # P60-TI-ALIGN: LP_BATTLE_DAMAGE——给予战斗伤害（spec §2.4.2 atom→trigger表：LP_BATTLE_DAMAGE→ON_BATTLE_DAMAGE）
    "LP_BATTLE_DAMAGE":         AtomSpec("LP_BATTLE_DAMAGE", 0.8, "battle", ["ON_BATTLE_DAMAGE"]),
    "PIERCING_DAMAGE":          AtomSpec("PIERCING_DAMAGE", 0.5, "battle", []),
    "BATTLE_DAMAGE_DOUBLE":     AtomSpec("BATTLE_DAMAGE_DOUBLE", 1.0, "battle", []),
    "CHANGE_BATTLE_POSITION":   AtomSpec("CHANGE_BATTLE_POSITION", 0.8, "battle", ["ON_BATTLE_PHASE"]),
    "BATTLE_POSITION_CHANGE":   AtomSpec("BATTLE_POSITION_CHANGE", 0.6, "battle", []),
    "ATTACK_WHILE_DEFENSE":    AtomSpec("ATTACK_WHILE_DEFENSE", 0.8, "battle", []),
    "DEF_AS_ATK":              AtomSpec("DEF_AS_ATK", 0.7, "battle", []),
    "FORCED_ATTACK":           AtomSpec("FORCED_ATTACK", -0.6, "battle", []),

    # ── 装备 ──
    "EQUIP_OPPONENT":           AtomSpec("EQUIP_OPPONENT", 1.5, "equip", []),
    "EQUIP_FROM_FIELD_TO_SELF": AtomSpec("EQUIP_FROM_FIELD_TO_SELF", 1.0, "equip", ["ON_EQUIPPED"]),
    "EQUIP_TRANSFER":           AtomSpec("EQUIP_TRANSFER", 1.5, "equip", ["ON_EQUIPPED"]),
    "EQUIP_SELF":               AtomSpec("EQUIP_SELF", 1.0, "equip", ["ON_EQUIPPED"]),
    "SET_IN_SLOT":              AtomSpec("SET_IN_SLOT", 1.2, "equip", []),

    # ── 杂项 ──
    "NAME_CHANGE":              AtomSpec("NAME_CHANGE", 1.0, "misc", []),
    "EFFECT_COPY":              AtomSpec("EFFECT_COPY", 2.5, "misc", []),
    "EFFECT_APPLY":             AtomSpec("EFFECT_APPLY", 1.8, "misc", []),
    "MATERIAL_ROLE_FLEX":       AtomSpec("MATERIAL_ROLE_FLEX", 1.3, "misc", []),
    "MATERIAL_ARCHETYPE_GRANT": AtomSpec("MATERIAL_ARCHETYPE_GRANT", 1.0, "misc", []),
    "FUSION_SUBSTITUTE":       AtomSpec("FUSION_SUBSTITUTE", 1.5, "misc", []),
    "DICE_ROLL":                AtomSpec("DICE_ROLL", 0.4, "misc", []),
    "COIN_TOSS":                AtomSpec("COIN_TOSS", 0.4, "misc", []),
    "SHUFFLE_INTO_DECK":        AtomSpec("SHUFFLE_INTO_DECK", 0.5, "misc", []),
    "CONFIRM_DECK_TOP":         AtomSpec("CONFIRM_DECK_TOP", 0.2, "misc", []),
    "DECK_TOP_SCOUT":           AtomSpec("DECK_TOP_SCOUT", 0.6, "misc", []),
    "DECK_SHUFFLE":             AtomSpec("DECK_SHUFFLE", 0.1, "misc", []),
    # ── P57-FIX-2: 效果副作用自毁 ──
    "SELF_DESTRUCT_AS_CONSEQUENCE": AtomSpec("SELF_DESTRUCT_AS_CONSEQUENCE", -1.5, "misc", ["ON_DESTROYED"]),
    # ── P51-ARCH-1: 条件性通常召唤成本减免 ──
    "EXTRA_NORMAL_SUMMON":          AtomSpec("EXTRA_NORMAL_SUMMON", 2.5, "summon", []),
    "NORMAL_SUMMON_COST_REDUCTION":  AtomSpec("NORMAL_SUMMON_COST_REDUCTION", 2.0, "summon", []),
    # ── P51-ARCH-2: 条件性自身行为限制 ──
    "SELF_BEHAVIOR_RESTRICTION":     AtomSpec("SELF_BEHAVIOR_RESTRICTION", -1.2, "misc", []),
    # ── P54-ARCH-1: 元效果类型 ──
    "META_SPELL_SPEED_UPGRADE":      AtomSpec("META_SPELL_SPEED_UPGRADE", 4.0, "meta", []),
    "META_ACTIVATION_TIMING_EXPAND":  AtomSpec("META_ACTIVATION_TIMING_EXPAND", 3.0, "meta", []),
    "META_PROTECTION_GRANT":         AtomSpec("META_PROTECTION_GRANT", 2.5, "meta", []),
    "META_ATK_DEF_AURA":             AtomSpec("META_ATK_DEF_AURA", 1.5, "meta", []),
    # ── P57-FIX-3: 元反制保护 ──
    "META_COUNTER_PROTECTION":       AtomSpec("META_COUNTER_PROTECTION", 2.5, "meta", []),
    # ── EE umbrella (对应 §2.3.2.4 MetaEffectGrant) ──
    "META_EFFECT_GRANT":              AtomSpec("META_EFFECT_GRANT", 3.0, "meta", []),
    # ── 二重/当作通常怪兽使用（Gemini clause）──
    "TREATED_AS_NORMAL_MONSTER":     AtomSpec("TREATED_AS_NORMAL_MONSTER", 0.5, "misc", []),
    # ── 当作XX怪兽使用（卡通/灵魂/二重/反转/同盟等能力赋予）──
    "MONSTER_ABILITY_GRANT":     AtomSpec("MONSTER_ABILITY_GRANT", 0.5, "misc", []),

    # ── P50-FIX-1: 光环型负面PASSIVE ──
    "NEGATIVE_AURA":                 AtomSpec("NEGATIVE_AURA", -1.5, "misc", []),
    # ── P50-ARCH-1: 字段级场上数量锁（扣分由icp.py FIELD_STATE_CONSTRAINT处理）──
    "FIELD_ARCHETYPE_LIMIT":           AtomSpec("FIELD_ARCHETYPE_LIMIT", 0.0, "misc", []),
    # ── P50-ARCH-1: 状态条件自毁 ──
    "PASSIVE_CONDITIONAL_SELF_DESTROY": AtomSpec("PASSIVE_CONDITIONAL_SELF_DESTROY", -2.0, "misc", ["ON_DESTROYED"]),
    # ── P46-GAP-5: 不能直接攻击 ──
    "RIDER_CANNOT_DIRECT_ATTACK":   AtomSpec("RIDER_CANNOT_DIRECT_ATTACK", -0.8, "misc", []),
    "RIDER_CANNOT_ATTACK":          AtomSpec("RIDER_CANNOT_ATTACK", -1.2, "misc", []),
    # ── 1082946: 回合计算前进 ──
    "TURN_COUNT_ADVANCE":          AtomSpec("TURN_COUNT_ADVANCE", 1.0, "misc", []),
    # ── PENDULUM_SCALE_CHANGE: 灵摆刻度上升/下降 ──
    "PENDULUM_SCALE_CHANGE":       AtomSpec("PENDULUM_SCALE_CHANGE", 0.5, "misc", []),
    # ── FIELD_SPELL_GRANT: 场地变成指定场地魔法 ──
    "FIELD_SPELL_GRANT":           AtomSpec("FIELD_SPELL_GRANT", 1.5, "misc", []),
    # ── ZONE_RELOCATE: 怪兽在主要怪兽区域之间移动位置 ──
    "ZONE_RELOCATE":               AtomSpec("ZONE_RELOCATE", 1.0, "misc", []),
    # ── ZONE_SWAP: 两只怪兽交换位置 ──
    "ZONE_SWAP":                   AtomSpec("ZONE_SWAP", 1.5, "misc", []),
    # ── HAND_INSPECT: 查看对方手卡（信息获取，非公开/非持续）──
    "HAND_INSPECT":                AtomSpec("HAND_INSPECT", 0.8, "misc", []),
    # ── LOCK_HAND_REVEAL: 双方玩家手卡全部持续公开 ──
    "LOCK_HAND_REVEAL":            AtomSpec("LOCK_HAND_REVEAL", 1.5, "lock", []),
    # ── TURN_SKIP: 跳过对手回合 ──
    "TURN_SKIP_OPPONENT":          AtomSpec("TURN_SKIP_OPPONENT", 5.0, "lock", []),
    # ── BATTLE_PHASE_SKIP_SELF: 跳过自己回合的战斗阶段（自肃/弱点）──
    "BATTLE_PHASE_SKIP_SELF":      AtomSpec("BATTLE_PHASE_SKIP_SELF", -1.5, "lock", []),
    # ── BATTLE_PHASE_LOCK_OPPONENT: 封锁对方本回合的战斗阶段（对方不能进行战斗阶段）──
    "BATTLE_PHASE_LOCK_OPPONENT":  AtomSpec("BATTLE_PHASE_LOCK_OPPONENT", 2.5, "battle", []),
    # ── BATTLE_PHASE_END: 主动结束战斗阶段（对方/双方战阶中断）──
    "BATTLE_PHASE_END":            AtomSpec("BATTLE_PHASE_END", 2.0, "battle", []),
    # ── SKIP_TO_END_PHASE: 变成这个回合的结束阶段（跳过剩余阶段直接进入结束阶段）──
    "SKIP_TO_END_PHASE":           AtomSpec("SKIP_TO_END_PHASE", 2.5, "battle", []),
    # ── TRANSFER_MATERIAL: 超量素材转移（怪兽之间移动超量素材）──
    "TRANSFER_MATERIAL":           AtomSpec("TRANSFER_MATERIAL", 1.5, "misc", []),

    # ── DETACH_XYZ_MATERIAL: 取除超量素材作为效果（非cost、非代破）──
    "DETACH_XYZ_MATERIAL":         AtomSpec("DETACH_XYZ_MATERIAL", 1.0, "misc", []),

    # ── LOCK_FIELD_SIZE: 场上卡片数量限制（双方不能超过N张）──
    "LOCK_FIELD_SIZE":             AtomSpec("LOCK_FIELD_SIZE", 2.0, "lock", []),

    # ── LOCK_HAND_LIMIT: 手卡限制数量（双方手卡上限变成N张）──
    "LOCK_HAND_LIMIT":             AtomSpec("LOCK_HAND_LIMIT", 2.5, "lock", []),
    # ── LOCK_REMOVE_HAND_LIMIT: 手卡限制解除（双方没有手卡数量限制）──
    "LOCK_REMOVE_HAND_LIMIT":      AtomSpec("LOCK_REMOVE_HAND_LIMIT", 1.5, "lock", []),

    # ── LOCK_SKIP_MAIN_PHASE_1: 跳过对方主要阶段1（锁定/跳过效果）──
    "LOCK_SKIP_MAIN_PHASE_1":      AtomSpec("LOCK_SKIP_MAIN_PHASE_1", 2.5, "lock", []),
    # ── LOCK_SKIP_MAIN_PHASE_2: 跳过主要阶段2（锁定/跳过效果）──
    "LOCK_SKIP_MAIN_PHASE_2":      AtomSpec("LOCK_SKIP_MAIN_PHASE_2", 2.5, "lock", []),

    # ── ALT_WIN_CONDITION: 特殊胜利条件（决斗胜利等）──
    "ALT_WIN_CONDITION":        AtomSpec("ALT_WIN_CONDITION", 5.0, "win", []),

    # ── 卡级声明原子（declaration_atoms，2026-08-09 由 Card 散字段迁移）──
    # 纯结构/数据声明，base_value=0，不进 ICP 聚合（不在 effect.atoms 中），各维度显式消费
    "NAME_REFERENCE":              AtomSpec("NAME_REFERENCE", 0.0, "declaration", []),
    "FIELD_REFERENCE":             AtomSpec("FIELD_REFERENCE", 0.0, "declaration", []),
    "RITUAL_SPELL_REQUIRED":       AtomSpec("RITUAL_SPELL_REQUIRED", 0.0, "declaration", []),
    "TREATED_AS_NAME":             AtomSpec("TREATED_AS_NAME", 0.0, "declaration", []),
    "CANNOT_NORMAL_SUMMON":        AtomSpec("CANNOT_NORMAL_SUMMON", 0.0, "declaration", []),
    "CANNOT_SPECIAL_SUMMON":       AtomSpec("CANNOT_SPECIAL_SUMMON", 0.0, "declaration", []),
    "FIELD_SLOT_LIMIT":            AtomSpec("FIELD_SLOT_LIMIT", 0.0, "declaration", []),
    "CONDITIONAL_SELF_DESTRUCT":   AtomSpec("CONDITIONAL_SELF_DESTRUCT", 0.0, "declaration", []),
    "SUMMON_FREQUENCY_RESTRICTION": AtomSpec("SUMMON_FREQUENCY_RESTRICTION", 0.0, "declaration", []),
    "EQUIPMENT_CAP":               AtomSpec("EQUIPMENT_CAP", 0.0, "declaration", []),
    "USE_RESTRICTION":             AtomSpec("USE_RESTRICTION", 0.0, "declaration", []),
    # ── FREQUENCY_RESTRICTION: 效果级频率限制原子（2026-08-11 由 Effect.frequency_restriction 迁移）──
    # 乘数原子：base_value = 频率乘数（FREQUENCY 表），is_multiplier=True，聚合时跳过加法改作整体乘数
    "FREQUENCY_RESTRICTION":       AtomSpec("FREQUENCY_RESTRICTION", 0.0, "frequency", []),
}
