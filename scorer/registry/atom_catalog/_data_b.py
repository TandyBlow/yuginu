"""_data_b — 由 atom_catalog.py 拆出"""


from ._spec import AtomSpec

_CATALOG_B: dict[str, AtomSpec] = {
    # ── 去除 ──
    "DESTROY":               AtomSpec("DESTROY", 2.0, "removal", ["ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_BATTLE_DESTROYED", "ON_SENT_TO_GY"]),
    "DESTROY_MASS":          AtomSpec("DESTROY_MASS", 3.5, "removal", ["ON_DESTROYED", "ON_EFFECT_DESTROYED"]),
    "DESTROY_MULTI":         AtomSpec("DESTROY_MULTI", 2.0, "removal", ["ON_DESTROYED"]),
    "RULE_DESTROY":           AtomSpec("RULE_DESTROY", 2.5, "removal", ["ON_DESTROYED"]),
    "BANISH":                AtomSpec("BANISH", 2.5, "removal", ["ON_BANISHED"]),
    "BANISH_FACEDOWN":       AtomSpec("BANISH_FACEDOWN", 3.2, "removal", ["ON_BANISHED"]),
    "BOUNCE":                AtomSpec("BOUNCE", 1.5, "removal", ["ON_RETURNED_TO_HAND"]),
    "BOUNCE_MASS":           AtomSpec("BOUNCE_MASS", 3.2, "removal", ["ON_RETURNED_TO_HAND"]),
    "SPIN":                  AtomSpec("SPIN", 1.8, "removal", ["ON_RETURNED_TO_DECK"]),
    "SPIN_TO_BOTTOM":        AtomSpec("SPIN_TO_BOTTOM", 1.9, "removal", ["ON_RETURNED_TO_DECK"]),
    "SEND_TO_GY":            AtomSpec("SEND_TO_GY", 2.0, "removal", ["ON_SENT_TO_GY"]),
    "SEND_SELF_FIELD_TO_GY": AtomSpec("SEND_SELF_FIELD_TO_GY", -2.5, "removal", ["ON_SENT_TO_GY"]),
    "TRIBUTE":               AtomSpec("TRIBUTE", 2.5, "removal", ["ON_TRIBUTED"]),
    "TAKE_CONTROL_FROM_OPPONENT": AtomSpec("TAKE_CONTROL_FROM_OPPONENT", 2.5, "removal", []),
    "SELF_RETURN_TO_HAND":   AtomSpec("SELF_RETURN_TO_HAND", -2.5, "removal", ["ON_RETURNED_TO_HAND"]),
    "BANISH_SELF":           AtomSpec("BANISH_SELF", -2.0, "removal", ["ON_BANISHED"]),
    "GIVE_CONTROL_TO_OPPONENT": AtomSpec("GIVE_CONTROL_TO_OPPONENT", -0.5, "removal", []),
    "CONTROL_LOCK":             AtomSpec("CONTROL_LOCK", 0.8, "protection", []),
    "SET_FACEDOWN":          AtomSpec("SET_FACEDOWN", 1.2, "removal", []),
    "FLIP_FACE_UP":          AtomSpec("FLIP_FACE_UP", 1.0, "removal", []),

    # ── 无效 / 阻抗 ──
    # 无效是效果的产出，不产生新的触发事件。ON_OTHER_CARD_ACTIVATE 是被无效卡自身的触发条件，不是无效行为产生的事件。
    "NEGATE_EFFECT_AND_DESTROY":    AtomSpec("NEGATE_EFFECT_AND_DESTROY", 3.5, "negate", []),
    "NEGATE_ACTIVATION":           AtomSpec("NEGATE_ACTIVATION", 3.0, "negate", []),
    "NEGATE_ACTIVATION_AND_DESTROY": AtomSpec("NEGATE_ACTIVATION_AND_DESTROY", 4.0, "negate", []),
    "NEGATE_EFFECT_UNTIL_END":       AtomSpec("NEGATE_EFFECT_UNTIL_END", 2.5, "negate", []),
    "NEGATE_EFFECT":                AtomSpec("NEGATE_EFFECT", 3.0, "negate", []),
    "NEGATE_EFFECT_WHILE_FIELD":    AtomSpec("NEGATE_EFFECT_WHILE_FIELD", 3.0, "negate", []),
    "NEGATE_SUMMON":                AtomSpec("NEGATE_SUMMON", 3.5, "negate", ["ON_SPECIAL_SUMMON_ATTEMPT"]),
    "NEGATE_ATTACK":                AtomSpec("NEGATE_ATTACK", 1.5, "negate", []),
    "NEGATE_ALL_ON_FIELD":          AtomSpec("NEGATE_ALL_ON_FIELD", 4.0, "negate", []),
    "ANTI_CHAIN":                   AtomSpec("ANTI_CHAIN", 3.5, "negate", []),

    # ── 封锁（§G1 L4292-4306 基准值）──
    "LOCK_SEARCH_DECK":         AtomSpec("LOCK_SEARCH_DECK", 3.5, "lock", []),
    "LOCK_SS_FROM_DECK":        AtomSpec("LOCK_SS_FROM_DECK", 3.0, "lock", []),
    "LOCK_SS_FROM_EXTRA":       AtomSpec("LOCK_SS_FROM_EXTRA", 2.5, "lock", []),
    "LOCK_SS_FROM_GY":          AtomSpec("LOCK_SS_FROM_GY", 2.5, "lock", []),
    "LOCK_DECK_TO_GY":          AtomSpec("LOCK_DECK_TO_GY", 3.0, "lock", []),
    "GY_BANISH_MACRO":          AtomSpec("GY_BANISH_MACRO", 3.0, "lock", []),
    "LOCK_ACTIVATE_SPELL":      AtomSpec("LOCK_ACTIVATE_SPELL", 2.0, "lock", []),
    "LOCK_ACTIVATE_TRAP":       AtomSpec("LOCK_ACTIVATE_TRAP", 1.5, "lock", []),
    "LOCK_ACTIVATE_SPELL_TRAP": AtomSpec("LOCK_ACTIVATE_SPELL_TRAP", 2.5, "lock", []),
    "LOCK_ACTIVATE_EFFECT":     AtomSpec("LOCK_ACTIVATE_EFFECT", 3.5, "lock", []),
    "LOCK_NO_SS_AT_ALL":        AtomSpec("LOCK_NO_SS_AT_ALL", 4.0, "lock", []),
    "LOCK_DESTROY_CARD":        AtomSpec("LOCK_DESTROY_CARD", 2.0, "lock", []),
    "ATTACK_LOCK_TARGET":       AtomSpec("ATTACK_LOCK_TARGET", 1.2, "lock", ["ON_ATTACK_DECLARED"]),
    "SELF_ATTACK_LOCK":         AtomSpec("SELF_ATTACK_LOCK", -0.5, "lock", []),
    "LOCK_OPPONENT_ZONE":       AtomSpec("LOCK_OPPONENT_ZONE", 1.5, "lock", []),
    "LOCK_BATTLE_POSITION":    AtomSpec("LOCK_BATTLE_POSITION", 1.8, "lock", []),
    "LOCK_NO_FLIP_SUMMON":     AtomSpec("LOCK_NO_FLIP_SUMMON", 1.8, "lock", []),
    "LOCK_DECLARATION_CHOICE": AtomSpec("LOCK_DECLARATION_CHOICE", 3.0, "lock", []),  # §G1 P34：宣言选择合成原子（值=动态max×flex，此处仅占位基准）
    "LOCK_SUMMON_TYPE":        AtomSpec("LOCK_SUMMON_TYPE", 2.0, "lock", []),
    "LOCK_SS_FROM_BANISH":     AtomSpec("LOCK_SS_FROM_BANISH", 1.5, "lock", []),
    "LOCK_SPECIFIC_ZONE":      AtomSpec("LOCK_SPECIFIC_ZONE", 2.0, "lock", []),
    "LOCK_GRAVEYARD_ACTIVATION": AtomSpec("LOCK_GRAVEYARD_ACTIVATION", 2.0, "lock", []),
    "LOCK_BANISH_ACTIVATION":  AtomSpec("LOCK_BANISH_ACTIVATION", 1.5, "lock", []),

    # ── 保护 ──
    "TARGET_IMMUNE":                    AtomSpec("TARGET_IMMUNE", 1.5, "protection", []),
    "TARGET_IMMUNE_CANNOT_BE_TARGETED": AtomSpec("TARGET_IMMUNE_CANNOT_BE_TARGETED", 1.6, "protection", []),
    "IMMUNE_ACTIVATED_EFFECTS":         AtomSpec("IMMUNE_ACTIVATED_EFFECTS", 2.0, "protection", []),  # §6.1: 免疫发动效果
    "BANISH_IMMUNE":                    AtomSpec("BANISH_IMMUNE", 1.5, "protection", []),                # §6.1: 除外免疫
    "EFFECT_DESTROY_IMMUNE":            AtomSpec("EFFECT_DESTROY_IMMUNE", 2.0, "protection", []),
    "BATTLE_DESTROY_IMMUNE":            AtomSpec("BATTLE_DESTROY_IMMUNE", 1.2, "protection", []),
    "UNAFFECTED_BY_SPECIFIC_CARD":      AtomSpec("UNAFFECTED_BY_SPECIFIC_CARD", 2.0, "protection", []),
    "UNAFFECTED_BY_EFFECTS":            AtomSpec("UNAFFECTED_BY_EFFECTS", 3.0, "protection", []),
    "TRIBUTE_IMMUNE":                   AtomSpec("TRIBUTE_IMMUNE", 1.5, "protection", []),
    "CANNOT_BE_ATTACK_TARGET":          AtomSpec("CANNOT_BE_ATTACK_TARGET", 0.8, "protection", []),
    "DESTROY_SUBSTITUTE":               AtomSpec("DESTROY_SUBSTITUTE", 1.8, "protection", []),
    "DESTROY_SUBSTITUTE_SEND_SELF":     AtomSpec("DESTROY_SUBSTITUTE_SEND_SELF", 2.0, "protection", []),
    "DESTROY_SUBSTITUTE_TRIBUTE_SELF":  AtomSpec("DESTROY_SUBSTITUTE_TRIBUTE_SELF", 2.0, "protection", []),
    "DESTROY_SUBSTITUTE_BANISH_SELF":   AtomSpec("DESTROY_SUBSTITUTE_BANISH_SELF", 2.2, "protection", []),
    "DESTROY_SUBSTITUTE_DETACH":        AtomSpec("DESTROY_SUBSTITUTE_DETACH", 2.0, "protection", []),
    "TRIBUTE_SUBSTITUTE_DOUBLE":        AtomSpec("TRIBUTE_SUBSTITUTE_DOUBLE", 1.2, "protection", []),
    "RITUAL_TRIBUTE_SUBSTITUTE":          AtomSpec("RITUAL_TRIBUTE_SUBSTITUTE", 1.5, "protection", []),
    # 光环型保护（授予他人）
    "BATTLE_DESTROY_IMMUNE_AURA":       AtomSpec("BATTLE_DESTROY_IMMUNE_AURA", 2.2, "protection", []),
    "EFFECT_DESTROY_IMMUNE_AURA":       AtomSpec("EFFECT_DESTROY_IMMUNE_AURA", 3.0, "protection", []),
    "TARGET_IMMUNE_AURA":               AtomSpec("TARGET_IMMUNE_AURA", 2.5, "protection", []),
    "TARGET_REDIRECT":                  AtomSpec("TARGET_REDIRECT", 1.5, "protection", []),
    "ATTACK_REDIRECT":                 AtomSpec("ATTACK_REDIRECT", 1.5, "battle", ["ON_ATTACK_DECLARED"]),

    # ── LP ──
    "BATTLE_DAMAGE_REFLECT":   AtomSpec("BATTLE_DAMAGE_REFLECT", 2.0, "lp", ["ON_BATTLE_DAMAGE"]),
    "LP_HALVE":                 AtomSpec("LP_HALVE", 4.0, "lp", ["ON_LP_CHANGE"]),
    "LP_DAMAGE":                AtomSpec("LP_DAMAGE", 0.5, "lp", ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"], damage_amount_factor=0.5),
    "LP_DAMAGE_EQUAL_TO_ATK":   AtomSpec("LP_DAMAGE_EQUAL_TO_ATK", 1.0, "lp", ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"], damage_amount_factor=None),
    "LP_DAMAGE_EFFECT":         AtomSpec("LP_DAMAGE_EFFECT", 0.5, "lp", ["ON_EFFECT_DAMAGE"], damage_amount_factor=0.5),
    "LP_RECOVER":               AtomSpec("LP_RECOVER", 0.3, "lp", ["ON_LP_CHANGE"]),
    # P??-FIX: 效果伤害→LP回复转化——将对方伤害效果转化为基本分回复(如伤害吞噬者)
    # 高于LP_DAMAGE_NEGATE(1.5)因为不仅防伤害还转化为LP收益
    "LP_RECOVER_FROM_DAMAGE":   AtomSpec("LP_RECOVER_FROM_DAMAGE", 2.0, "lp", []),
    "SELF_LP_DAMAGE":           AtomSpec("SELF_LP_DAMAGE", -0.3, "lp", []),
    # P52-FIX-2: LP_DAMAGE_AMOUNT——按伤害量分段(实际值由icp.py中damage_amount动态计算；damage_amount_factor列供ATOM_BASE_VALUES扩展表使用)
    "LP_DAMAGE_SCALED":         AtomSpec("LP_DAMAGE_SCALED", 0.5, "lp", ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"], damage_amount_factor=0.5),
    # §4.3: LP免伤（LP_DAMAGE_NEGATE）——战斗/效果伤害变成0（保护性，非Lock自肃）
    "LP_DAMAGE_NEGATE":         AtomSpec("LP_DAMAGE_NEGATE", 1.5, "lp", []),
    "LP_DAMAGE_NEGATE_ALL":     AtomSpec("LP_DAMAGE_NEGATE_ALL", 2.25, "lp", []),
    # 战斗伤害减半（"变成一半"，非完全免伤）
    "LP_DAMAGE_HALF":           AtomSpec("LP_DAMAGE_HALF", 0.75, "lp", []),
    # ── LPコスト軽減/免除（「发动魔法卡时不需支付基本分」等）──
    "LP_COST_NEGATE":           AtomSpec("LP_COST_NEGATE", 2.0, "lp", []),
    # ── LP交换（「双方基本分交换」等）──
    "LP_SWAP":                  AtomSpec("LP_SWAP", 2.0, "lp", ["ON_LP_CHANGE"]),

    # ── 数值变更 ──
    "ATK_GAIN":                 AtomSpec("ATK_GAIN", 0.4, "stat", []),
    "ATK_GAIN_WHILE_ON_FIELD":  AtomSpec("ATK_GAIN_WHILE_ON_FIELD", 0.38, "stat", []),
    "ATK_GAIN_TEMPORARY":       AtomSpec("ATK_GAIN_TEMPORARY", 0.28, "stat", []),
    "DEF_GAIN":                 AtomSpec("DEF_GAIN", 0.3, "stat", []),
    # P53-ARCH-8: ATK_BECOME/DEF_BECOME——绝对数值变更（"变成N"），使用非线性映射公式
    # base_value为占位值，实际由icp.py中的ATK_NORM/DEF_NORM非线性表动态计算
    "ATK_BECOME":               AtomSpec("ATK_BECOME", 0.4, "stat", []),
    "DEF_BECOME":               AtomSpec("DEF_BECOME", 0.3, "stat", []),
    "ATK_DEF_SWAP":             AtomSpec("ATK_DEF_SWAP", 2.0, "stat", []),
    "LEVEL_CHANGE":             AtomSpec("LEVEL_CHANGE", 0.5, "stat", ["ON_ANY"]),
    "LEVEL_CHANGE_SELF":        AtomSpec("LEVEL_CHANGE_SELF", 0.5, "stat", ["ON_ANY"]),
    "LEVEL_CHANGE_OTHER":       AtomSpec("LEVEL_CHANGE_OTHER", 0.3, "stat", ["ON_ANY"]),
    "LEVEL_MODULATION":         AtomSpec("LEVEL_MODULATION", 0.6, "stat", []),
    "ATTRIBUTE_GRANT":          AtomSpec("ATTRIBUTE_GRANT", 0.4, "stat", []),
    "ATTRIBUTE_GRANT_ALL":      AtomSpec("ATTRIBUTE_GRANT_ALL", 0.6, "stat", []),
    "ATTRIBUTE_CHANGE":         AtomSpec("ATTRIBUTE_CHANGE", 0.3, "stat", []),   # 补充24
    "RACE_GRANT":               AtomSpec("RACE_GRANT", 0.4, "stat", []),
    "RACE_GRANT_ALL":           AtomSpec("RACE_GRANT_ALL", 1.2, "stat", []),
    "RACE_CHANGE":              AtomSpec("RACE_CHANGE", 0.3, "stat", []),        # 补充24

    "COUNTER_PLACE":            AtomSpec("COUNTER_PLACE", 0.3, "stat", ["ON_ANY"]),
    "COUNTER_REMOVE":           AtomSpec("COUNTER_REMOVE", -0.3, "stat", []),
}
