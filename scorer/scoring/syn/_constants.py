"""_constants — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)


_CORE_ROLES = ["Starter", "Extender", "Searcher", "EndBoard", "Handtrap", "Recovery", "BoardBreaker"]


_OTHER_ROLE_SCORES = {
    "Floater": 0.8, "FusionPayout": 2.0, "LinkClimber": 2.0, "TributeFodder": 1.2,
    "SelfSacrificingProtector": 1.6, "CounterTrap": 1.5, "SpellRemoval": 1.0, "NegateBait": 0.5,
    "DrawEngine": 1.0, "Floodgate": 1.5, "RateLimiter": 0.8, "SpellTrapRemoval": 1.0,
}


# §5.2 listener_specificity: 触发条件固有特异性评分
# 0.0 = 最泛用(任何召唤/SS都触发) → 重折扣
# 1.0 = 最特异(仅特定召唤方式/事件触发) → 无折扣
# 用于 TI 计算中修正泛用监听者(手坑/泛用终端)TI 虚高问题
_TRIGGER_INHERENT_SPECIFICITY: Dict[str, float] = {
    # --- 极度泛用(0.0-0.1): 任何召唤/SS/通用事件都触发 ---
    "ON_SUMMON": 0.0,
    "ON_SPECIAL_SUMMON": 0.0,
    "ON_ANY": 0.05,
    # --- 高度泛用(0.1-0.2): 常见破坏/送墓/除外/抽卡 ---
    "ON_DESTROYED": 0.10,
    "ON_SENT_TO_GY": 0.10,
    "ON_BANISHED": 0.10,
    "ON_RETURNED_TO_HAND": 0.10,
    "ON_RETURNED_TO_DECK": 0.10,
    "ON_LP_CHANGE": 0.10,
    "ON_DRAW": 0.15,
    "ON_ADDED_TO_HAND": 0.15,
    "ON_DISCARD": 0.15,
    "ON_BATTLE_DAMAGE": 0.15,
    "ON_TRIBUTED": 0.20,
    # --- 中度特异(0.25-0.50): 有子类型/来源约束 ---
    "ON_NORMAL_SUMMON": 0.30,
    "ON_BATTLE_DESTROYED": 0.30,
    "ON_EFFECT_DESTROYED": 0.40,
    "ON_EFFECT_DAMAGE": 0.40,
    "ON_BANISHED_FROM_HAND": 0.45,
    "ON_BANISHED_FROM_GY": 0.45,
    "ON_BANISHED_FROM_FIELD": 0.45,
    "ON_BANISHED_FROM_DECK": 0.45,
    "ON_BANISHED_FROM_HAND_GY": 0.50,
    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER": 0.45,
    "ON_SENT_TO_GY_BY_OWN": 0.50,
    "ON_DESTROYED_BY_OWN": 0.50,
    # --- 高度特异(0.60-1.00): 特定召唤方式/稀有事件 ---
    "ON_DETACHED_AS_XYZ_MATERIAL": 0.60,
    "ON_EQUIPPED": 0.70,
    "ON_ATTACHED_AS_XYZ_MATERIAL": 0.70,
    "ON_SPECIAL_SUMMON_ATTEMPT": 0.70,
    "ON_FUSION_SUMMON": 0.80,
    "ON_SYNCHRO_SUMMON": 0.80,
    "ON_XYZ_SUMMON": 0.80,
    "ON_LINK_SUMMON": 0.80,
    "ON_RITUAL_SUMMON": 0.80,
    "ON_OTHER_CARD_ACTIVATE": 0.60,
}

# scope约束附加特异性: TRIGGER_SOURCE_SCOPE 的 scope_type → bonus
_TRIGGER_SCOPE_SPECIFICITY_BONUS: Dict[str, float] = {
    "EXACT_NAME": 0.40,
    "ARCHETYPE": 0.35,
    "ARCHETYPE_MONSTER": 0.35,
    "ARCHETYPE_CARD": 0.35,
    "MONSTER_CARD_TYPE_SINGLE": 0.30,
    "RACE": 0.25,
    "ATTRIBUTE": 0.25,
    "ABILITY": 0.25,
    "SELF_ONLY": 0.20,
}


_ATOM_TO_TRIGGER_MAP: Dict[str, List[str]] = {
    # SS系列
    "SS_FROM_DECK": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_FROM_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_FROM_BANISH": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_FROM_HAND": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_FROM_EXTRA_DECK": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_HAND": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_HAND_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_BANISH": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_PENDULUM_ZONE": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_TOKEN": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_UNSPECIFIED": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    # 特定召唤方式 → 同时匹配泛用和具体
    "FUSION_SUMMON": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_FUSION_SUMMON"],
    "SYNCHRO_SUMMON": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_SYNCHRO_SUMMON"],
    "XYZ_SUMMON": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_XYZ_SUMMON"],
    "LINK_SUMMON": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_LINK_SUMMON"],
    "SS_RITUAL_FROM_HAND": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_RITUAL_SUMMON"],
    "SS_RITUAL_FROM_HAND_NO_SPELL": ["ON_RITUAL_SUMMON"],
    "SS_RITUAL_FROM_DECK": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_RITUAL_SUMMON"],
    # 去除
    "DESTROY": ["ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_BATTLE_DESTROYED", "ON_BATTLE_DESTROYED_OPPONENT_MONSTER", "ON_SENT_TO_GY"],
    "DESTROY_MASS": ["ON_DESTROYED", "ON_EFFECT_DESTROYED"],
    "DESTROY_MULTI": ["ON_DESTROYED"],
    # P60-TI-ALIGN: BANISH匹配所有ON_BANISHED_*子类型（spec §2.4.2 atom→trigger表）
    # 子类型匹配受source_locations约束检查（见atom_matches_trigger中的BANISH来源校验）
    "BANISH": ["ON_BANISHED", "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_GY",
               "ON_BANISHED_FROM_HAND_GY", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_DECK"],
    "BANISH_FACEDOWN": ["ON_BANISHED"],
    "BOUNCE": ["ON_RETURNED_TO_HAND"],
    "SPIN": ["ON_RETURNED_TO_DECK"],
    "SEND_TO_GY": ["ON_SENT_TO_GY"],
    "TRIBUTE": ["ON_TRIBUTED"],
    # 抽卡/检索
    "DRAW_PURE": ["ON_DRAW"],
    "DRAW_AND_REVEAL": ["ON_DRAW"],
    "DRAW_THEN_DISCARD": ["ON_DRAW"],
    "DRAW_THEN_RETURN": ["ON_DRAW"],
    "DRAW_THEN_BANISH": ["ON_DRAW"],
    "DRAW_UNTIL": ["ON_DRAW"],
    "PER_TURN_DRAW": ["ON_DRAW"],
    "SEARCH_EXACT_NAME": ["ON_ADDED_TO_HAND"],
    "SEARCH_ARCHETYPE": ["ON_ADDED_TO_HAND"],
    "SEARCH_RACE": ["ON_ADDED_TO_HAND"],
    "SEARCH_ATTRIBUTE": ["ON_ADDED_TO_HAND"],
    "SEARCH_LEVEL": ["ON_ADDED_TO_HAND"],
    "SEARCH_ANY_MONSTER": ["ON_ADDED_TO_HAND"],
    "SEARCH_ANY_CARD": ["ON_ADDED_TO_HAND"],
    "SELECT_ADD_TO_HAND": ["ON_ADDED_TO_HAND"],
    "SEARCH_ATK_DEF": ["ON_ADDED_TO_HAND"],
    "SEARCH_MULTI": ["ON_ADDED_TO_HAND"],
    "SEARCH_BY_MONSTER_CARD_TYPE": ["ON_ADDED_TO_HAND"],
    # 丢弃/堆墓
    "MILL_DECK_EXACT": ["ON_SENT_TO_GY"],
    "MILL_DECK_RANGE": ["ON_SENT_TO_GY"],
    "MILL_DECK_TOP": ["ON_SENT_TO_GY"],
    "MILL_HAND": ["ON_SENT_TO_GY", "ON_DISCARD"],
    "MILL_OPPONENT_DECK": ["ON_SENT_TO_GY"],
    # LP
    "LP_DAMAGE": ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"],
    "LP_DAMAGE_EQUAL_TO_ATK": ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"],
    "LP_DAMAGE_EFFECT": ["ON_EFFECT_DAMAGE"],
    "LP_DAMAGE_SCALED": ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"],
    "LP_RECOVER": ["ON_LP_CHANGE"],
    # PLACE系列（特殊召唤变体）
    "PLACE_FROM_DECK": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "PLACE_FROM_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "PLACE_FROM_HAND": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "PLACE_FROM_DECK_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "PLACE_FROM_HAND_DECK_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    # 战斗
    "DIRECT_ATTACK": ["ON_BATTLE_DAMAGE"],
    "MULTI_ATTACK": ["ON_BATTLE_DAMAGE"],
    "EXTRA_ATTACK": ["ON_BATTLE_DAMAGE"],
    # P60-TI-ALIGN: LP_BATTLE_DAMAGE——给予战斗伤害→ON_BATTLE_DAMAGE（spec §2.4.2 atom→trigger表）
    "LP_BATTLE_DAMAGE": ["ON_BATTLE_DAMAGE"],
    # XYZ素材
    "ATTACH_AS_XYZ_MATERIAL": ["ON_ATTACHED_AS_XYZ_MATERIAL"],
    # 装备
    "EQUIP_FROM_FIELD_TO_SELF": ["ON_EQUIPPED"],
    "EQUIP_TRANSFER": ["ON_EQUIPPED"],
    "EQUIP_SELF": ["ON_EQUIPPED"],
    # 攻击宣言锁定
    "ATTACK_LOCK_TARGET": ["ON_ATTACK_DECLARED"],
    # 自毁类
    "SELF_DESTRUCT_AS_CONSEQUENCE": ["ON_DESTROYED"],
    "PASSIVE_CONDITIONAL_SELF_DESTROY": ["ON_DESTROYED"],
    # 其他（无直接触发条件）
    "LEVEL_CHANGE": [],
    "LEVEL_CHANGE_SELF": [],
    "LEVEL_CHANGE_OTHER": [],
    "BATTLE_POSITION_CHANGE": [],
    "ATTRIBUTE_GRANT": [],
    "RACE_GRANT": [],
    "RACE_GRANT_ALL": [],
    # 表示形式变更（触发战斗阶段事件）
    "CHANGE_BATTLE_POSITION": ["ON_BATTLE_PHASE"],
    # 缺失的DRAW变体
    "DRAW_THEN_REVEAL": ["ON_DRAW"],
    "DRAW_PER_TURN": ["ON_DRAW"],
    "TRIGGER_DRAW": ["ON_DRAW"],
    "BOTH_DRAW": ["ON_DRAW"],
    # 缺失的去除变体
    "RULE_DESTROY": ["ON_DESTROYED"],
    "BOUNCE_MASS": ["ON_RETURNED_TO_HAND"],
    "SPIN_TO_BOTTOM": ["ON_RETURNED_TO_DECK"],
    "SELF_RETURN_TO_HAND": ["ON_RETURNED_TO_HAND"],
    # 无效系列——无效是效果产出，不产生新的触发事件。
    # ON_OTHER_CARD_ACTIVATE 是被无效卡自己的触发条件（如灰流丽自己触发于对方发动效果），
    # 不是无效行为本身产生的事件。
    "NEGATE_EFFECT_AND_DESTROY": [],
    "NEGATE_ACTIVATION": [],
    "NEGATE_ACTIVATION_AND_DESTROY": [],
    "NEGATE_EFFECT_ONLY": [],
    "NEGATE_EFFECT_PERMANENTLY": [],
    "NEGATE_ALL_ON_FIELD": [],
    "NEGATE_SUMMON": ["ON_SPECIAL_SUMMON_ATTEMPT"],
    # 指示物/等级变更（ON_ANY由TI跳过列表处理）
    "COUNTER_PLACE": ["ON_ANY"],
}
