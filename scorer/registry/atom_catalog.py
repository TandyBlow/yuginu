"""
registry/atom_catalog.py — 原子效果注册表（单一数据源）

所有原子效果类型在此统一定义：基准价值 + 产生的事件类型。
probability_tables、syn.py、causal_chain.py 均从此读取，
新增效果类型只需在此添加一行 + atom_extractor.py 加检测逻辑。
"""

from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class AtomSpec:
    """原子效果规格定义"""
    type: str                             # 原子类型名
    base_value: float                     # 基准价值
    category: str = ""                    # 分类: removal/summon/draw/search/protection/lock/lp/stat/misc
    produces_events: list[str] = field(default_factory=list)  # 产生的事件（用于SYN TI/TO链）
    # P52-FIX-2: LP_DAMAGE按伤害量分段因子（用于ATOM_BASE_VALUES扩展列）
    damage_amount_factor: float | None = None  # 非LP_DAMAGE类型为None，LP_DAMAGE类型为分段缩放因子


# ===== 主注册表 =====
# 在此添加新效果类型：一行定义，三处（base_value / event mapping）自动生效

ATOM_CATALOG: dict[str, AtomSpec] = {
    # ── 抽卡 / 检索 ──
    "DRAW_PURE":             AtomSpec("DRAW_PURE", 2.0, "draw", ["ON_DRAW"]),
    "DRAW_AND_REVEAL":       AtomSpec("DRAW_AND_REVEAL", 1.5, "draw", ["ON_DRAW"]),
    "DRAW_THEN_REVEAL":      AtomSpec("DRAW_THEN_REVEAL", 1.5, "draw", ["ON_DRAW"]),  # §3.2.1: 抽卡后展示
    "DRAW_THEN_DISCARD":     AtomSpec("DRAW_THEN_DISCARD", 1.2, "draw", ["ON_DRAW"]),
    "DRAW_THEN_RETURN":      AtomSpec("DRAW_THEN_RETURN", 0.8, "draw", ["ON_DRAW"]),  # §3.2.1: 抽卡后返回
    "DRAW_THEN_BANISH":      AtomSpec("DRAW_THEN_BANISH", 0.9, "draw", ["ON_DRAW"]),  # §3.2.1: 抽卡后除外
    "DRAW_UNTIL":            AtomSpec("DRAW_UNTIL", 1.2, "draw", ["ON_DRAW"]),
    "PER_TURN_DRAW":         AtomSpec("PER_TURN_DRAW", 1.8, "draw", ["ON_DRAW"]),
    "DRAW_PER_TURN":         AtomSpec("DRAW_PER_TURN", 1.8, "draw", ["ON_DRAW"]),    # §3.2.1: 每回合抽卡
    "TRIGGER_DRAW":          AtomSpec("TRIGGER_DRAW", 0.8, "draw", ["ON_DRAW"]),
    "OPPONENT_DRAW":         AtomSpec("OPPONENT_DRAW", -0.3, "draw", []),
    "BOTH_DRAW":             AtomSpec("BOTH_DRAW", 0.5, "draw", ["ON_DRAW"]),

    # P60-TI-ALIGN: 所有SEARCH原子产生ON_ADDED_TO_HAND事件（供TI匹配使用）
    "SEARCH_EXACT_NAME":     AtomSpec("SEARCH_EXACT_NAME", 1.5, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ARCHETYPE":      AtomSpec("SEARCH_ARCHETYPE", 1.8, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_RACE":           AtomSpec("SEARCH_RACE", 1.3, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ATTRIBUTE":      AtomSpec("SEARCH_ATTRIBUTE", 1.3, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_LEVEL":          AtomSpec("SEARCH_LEVEL", 1.2, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ATK_DEF":        AtomSpec("SEARCH_ATK_DEF", 1.0, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ANY_MONSTER":    AtomSpec("SEARCH_ANY_MONSTER", 1.5, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_BY_MONSTER_CARD_TYPE": AtomSpec("SEARCH_BY_MONSTER_CARD_TYPE", 1.55, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_ANY_CARD":       AtomSpec("SEARCH_ANY_CARD", 1.6, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_MULTI":          AtomSpec("SEARCH_MULTI", 1.6, "search", ["ON_ADDED_TO_HAND"]),
    "SELECT_ADD_TO_HAND":    AtomSpec("SELECT_ADD_TO_HAND", 1.0, "search", ["ON_ADDED_TO_HAND"]),
    "SEARCH_TO_EXTRA_DECK": AtomSpec("SEARCH_TO_EXTRA_DECK", 1.2, "search", []),

    # ── 堆墓 ──
    "MILL_DECK_EXACT":       AtomSpec("MILL_DECK_EXACT", 1.5, "mill", ["ON_SENT_TO_GY"]),
    "MILL_DECK_RANGE":       AtomSpec("MILL_DECK_RANGE", 1.2, "mill", ["ON_SENT_TO_GY"]),
    "MILL_DECK_TOP":         AtomSpec("MILL_DECK_TOP", 0.6, "mill", ["ON_SENT_TO_GY"]),
    "MILL_HAND":             AtomSpec("MILL_HAND", 0.3, "mill", ["ON_SENT_TO_GY", "ON_DISCARD"]),
    "MILL_OPPONENT_DECK":    AtomSpec("MILL_OPPONENT_DECK", 1.8, "mill", ["ON_SENT_TO_GY"]),

    # ── 回收 ──
    "RECOVER_TO_HAND":       AtomSpec("RECOVER_TO_HAND", 1.5, "recovery", []),
    "RECOVER_TO_FIELD":      AtomSpec("RECOVER_TO_FIELD", 2.0, "recovery", []),
    "RECOVER_TO_DECK":       AtomSpec("RECOVER_TO_DECK", 0.8, "recovery", []),
    "RECOVER_TO_EXTRA":      AtomSpec("RECOVER_TO_EXTRA", 1.0, "recovery", []),
    "RECOVER_BANISH_TO_GY":  AtomSpec("RECOVER_BANISH_TO_GY", 1.2, "recovery", []),
    "RETURN_TO_EXTRA_DECK":  AtomSpec("RETURN_TO_EXTRA_DECK", 1.5, "recovery", []),

    # ── 特殊召唤 ──
    "SS_FROM_DECK":          AtomSpec("SS_FROM_DECK", 2.5, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_FROM_GY":            AtomSpec("SS_FROM_GY", 2.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_FROM_BANISH":        AtomSpec("SS_FROM_BANISH", 1.8, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_FROM_HAND":          AtomSpec("SS_FROM_HAND", 1.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_FROM_EXTRA_DECK":    AtomSpec("SS_FROM_EXTRA_DECK", 2.2, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_UNSPECIFIED":        AtomSpec("SS_UNSPECIFIED", 1.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_HAND":     AtomSpec("SS_SELF_FROM_HAND", 0.8, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_GY":       AtomSpec("SS_SELF_FROM_GY", 1.5, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_HAND_GY":  AtomSpec("SS_SELF_FROM_HAND_GY", 1.22, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_BANISH":   AtomSpec("SS_SELF_FROM_BANISH", 1.8, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_SELF_FROM_PENDULUM_ZONE": AtomSpec("SS_SELF_FROM_PENDULUM_ZONE", 1.1, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_TOKEN":              AtomSpec("SS_TOKEN", 1.3, "summon", ["ON_SPECIAL_SUMMON"]),
    "FUSION_SUMMON":         AtomSpec("FUSION_SUMMON", 1.8, "summon", ["ON_FUSION_SUMMON", "ON_SPECIAL_SUMMON"]),
    "SYNCHRO_SUMMON":        AtomSpec("SYNCHRO_SUMMON", 1.8, "summon", ["ON_SYNCHRO_SUMMON", "ON_SPECIAL_SUMMON"]),
    "XYZ_SUMMON":            AtomSpec("XYZ_SUMMON", 2.0, "summon", ["ON_XYZ_SUMMON", "ON_SPECIAL_SUMMON"]),
    "LINK_SUMMON":           AtomSpec("LINK_SUMMON", 1.8, "summon", ["ON_LINK_SUMMON", "ON_SPECIAL_SUMMON"]),
    "PENDULUM_SUMMON":        AtomSpec("PENDULUM_SUMMON", 1.5, "summon", ["ON_SPECIAL_SUMMON"]),
    "SS_RITUAL_FROM_HAND":   AtomSpec("SS_RITUAL_FROM_HAND", 1.8, "summon", ["ON_RITUAL_SUMMON", "ON_SPECIAL_SUMMON"]),
    "SS_RITUAL_FROM_HAND_NO_SPELL": AtomSpec("SS_RITUAL_FROM_HAND_NO_SPELL", 2.0, "summon", ["ON_RITUAL_SUMMON"]),
    "SS_RITUAL_FROM_DECK":   AtomSpec("SS_RITUAL_FROM_DECK", 2.2, "summon", ["ON_RITUAL_SUMMON", "ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_DECK":       AtomSpec("PLACE_FROM_DECK", 2.2, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_GY":         AtomSpec("PLACE_FROM_GY", 2.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_HAND":       AtomSpec("PLACE_FROM_HAND", 1.5, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_DECK_GY":    AtomSpec("PLACE_FROM_DECK_GY", 2.0, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_FROM_HAND_DECK_GY": AtomSpec("PLACE_FROM_HAND_DECK_GY", 1.9, "summon", ["ON_SPECIAL_SUMMON"]),
    "PLACE_ON_DECK_TOP":    AtomSpec("PLACE_ON_DECK_TOP", 1.2, "misc", []),
    "PLACE_IN_PENDULUM_ZONE": AtomSpec("PLACE_IN_PENDULUM_ZONE", 2.0, "misc", []),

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
    "NEGATE_EFFECT_ONLY":           AtomSpec("NEGATE_EFFECT_ONLY", 2.5, "negate", []),
    "NEGATE_EFFECT_PERMANENTLY":    AtomSpec("NEGATE_EFFECT_PERMANENTLY", 3.0, "negate", []),
    "NEGATE_SUMMON":                AtomSpec("NEGATE_SUMMON", 3.5, "negate", ["ON_SPECIAL_SUMMON_ATTEMPT"]),
    "NEGATE_ATTACK":                AtomSpec("NEGATE_ATTACK", 1.5, "negate", []),
    "NEGATE_ALL_ON_FIELD":          AtomSpec("NEGATE_ALL_ON_FIELD", 4.0, "negate", []),
    "ANTI_CHAIN":                   AtomSpec("ANTI_CHAIN", 3.5, "negate", []),

    # ── 封锁 ──
    "LOCK_SEARCH_DECK":         AtomSpec("LOCK_SEARCH_DECK", 2.5, "lock", []),
    "LOCK_SS_FROM_DECK":        AtomSpec("LOCK_SS_FROM_DECK", 2.5, "lock", []),
    "LOCK_SS_FROM_EXTRA":       AtomSpec("LOCK_SS_FROM_EXTRA", 3.0, "lock", []),
    "LOCK_SS_FROM_GY":          AtomSpec("LOCK_SS_FROM_GY", 2.0, "lock", []),
    "LOCK_DECK_TO_GY":          AtomSpec("LOCK_DECK_TO_GY", 2.0, "lock", []),
    "GY_BANISH_MACRO":          AtomSpec("GY_BANISH_MACRO", 3.0, "lock", []),
    "LOCK_ACTIVATE_SPELL":      AtomSpec("LOCK_ACTIVATE_SPELL", 2.0, "lock", []),
    "LOCK_ACTIVATE_TRAP":       AtomSpec("LOCK_ACTIVATE_TRAP", 2.0, "lock", []),
    "LOCK_ACTIVATE_SPELL_TRAP": AtomSpec("LOCK_ACTIVATE_SPELL_TRAP", 3.0, "lock", []),
    "LOCK_ACTIVATE_EFFECT":     AtomSpec("LOCK_ACTIVATE_EFFECT", 3.5, "lock", []),
    "LOCK_NO_SS_AT_ALL":        AtomSpec("LOCK_NO_SS_AT_ALL", 4.0, "lock", []),
    "LOCK_DESTROY_CARD":        AtomSpec("LOCK_DESTROY_CARD", 2.0, "lock", []),
    "ATTACK_LOCK_TARGET":       AtomSpec("ATTACK_LOCK_TARGET", 1.2, "lock", ["ON_ATTACK_DECLARED"]),
    "SELF_ATTACK_LOCK":         AtomSpec("SELF_ATTACK_LOCK", -0.5, "lock", []),
    "LOCK_OPPONENT_ZONE":       AtomSpec("LOCK_OPPONENT_ZONE", 1.5, "lock", []),
    "LOCK_BATTLE_POSITION":    AtomSpec("LOCK_BATTLE_POSITION", 1.8, "lock", []),
    "LOCK_NO_FLIP_SUMMON":     AtomSpec("LOCK_NO_FLIP_SUMMON", 1.8, "lock", []),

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
    "COST_TRIBUTE_VARIABLE_EXPECTED": AtomSpec("COST_TRIBUTE_VARIABLE_EXPECTED", 1.5, "misc", []),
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
}


# ===== 派生数据 =====

def build_base_values() -> dict[str, float]:
    """从 ATOM_CATALOG 派生 ATOM_BASE_VALUES"""
    return {k: v.base_value for k, v in ATOM_CATALOG.items()}


def build_atom_to_events() -> dict[str, list[str]]:
    """从 ATOM_CATALOG 派生 原子→事件 映射"""
    return {k: v.produces_events for k, v in ATOM_CATALOG.items() if v.produces_events}


def build_event_to_atoms() -> dict[str, list[str]]:
    """从 ATOM_CATALOG 派生 事件→原子 映射（反向索引）"""
    result: dict[str, list[str]] = defaultdict(list)
    for name, spec in ATOM_CATALOG.items():
        for event in spec.produces_events:
            if name not in result[event]:
                result[event].append(name)
    return dict(result)


def build_damage_factors() -> dict[str, float | None]:
    """P52-FIX-2: 从 ATOM_CATALOG 派生 damage_amount_factor 映射表
    ATOM_BASE_VALUES扩展列——LP_DAMAGE类原子按damage_amount分段缩放时使用
    """
    return {k: v.damage_amount_factor for k, v in ATOM_CATALOG.items() if v.damage_amount_factor is not None}


# 预计算（模块加载时执行一次）
ATOM_BASE_VALUES: dict[str, float] = build_base_values()
ATOM_TO_EVENTS: dict[str, list[str]] = build_atom_to_events()
EVENT_TO_ATOMS: dict[str, list[str]] = build_event_to_atoms()
ATOM_DAMAGE_FACTORS: dict[str, float | None] = build_damage_factors()
