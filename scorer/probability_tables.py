"""
probability_tables.py — 全局概率常量与查找表
所有评分中使用的魔数集中于此，单点修改即可全局生效。
"""

# ===== 维度权重 =====
WEIGHTS_WITH_OPPONENT = [0.20, 0.25, 0.30, 0.15, 0.10]   # D₁~D₅
WEIGHTS_WITHOUT_OPPONENT = [0.235, 0.294, 0.353, 0, 0.118]

# ===== timing_word 乘数 =====
TIMING_WORD: dict[str, float] = {
    "IF": 1.0, "WHEN": 0.85, "AT_THE_MOMENT_OF": 1.0,
}

# ===== Spell Speed 乘数 =====
SPELL_SPEED: dict[int, float] = {0: 1.0, 1: 1.0, 2: 1.3, 3: 1.5}

# ===== 来源位置乘数 =====
SOURCE_LOCATION: dict[str, float] = {
    "HAND": 0.8, "DECK": 1.6, "GY": 1.5, "BANISH": 1.4,
    "EXTRA_DECK": 1.6, "EXTRA_DECK_FORMAL": 1.2, "FIELD": 0.9,
}

# ===== Scope Quality 乘数 =====
QUALITY: dict[str, float] = {
    "SELF_ONLY": 1.0, "EXACT_NAME": 0.90, "ARCHETYPE": 0.65,
    "ARCHETYPE_MONSTER": 0.55, "ARCHETYPE_CARD": 0.60,
    "RACE": 0.80, "ATTRIBUTE": 0.80, "LEVEL_EXACT": 0.75,
    "LEVEL_RANGE": 0.70, "ATK_RANGE": 0.72,
    "MONSTER_CARD_TYPE_SINGLE": 0.75, "ABILITY": 0.70, "CARD_TYPE": 0.85,
    "ANY_MONSTER": 1.0, "ANY_CARD": 1.0,
}
AND_COMPACT_PENALTY = 0.95

# ===== 频率限制乘数 =====
FREQUENCY: dict[str, float] = {
    "HARD_OPT_CARDNAME": 1.0, "HARD_OPT_CARDNAME_VARIANT_LAUNCH": 1.0,
    "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF": 1.0,
    "HARD_OPT_PER_EFFECT": 1.0, "CHOOSE_ONE_PER_TURN": 1.0,
    "ONE_TIME_USE": 1.0, "SOFT_OPT": 1.5, "NO_RESTRICTION": 2.0,
    "RESOURCE_BOUNDED": 1.2,  # 实际由素材/指示物数量动态计算
}

# ===== timing_window 完整表 =====
TIMING_WINDOW: dict[str, float] = {
    "IGNITION": 1.0, "IGNITION_FROM_HAND": 1.0,
    "IGNITION_FROM_PENDULUM_ZONE": 1.0, "ON_ACTIVATION_CONDITIONAL": 1.0,
    "ON_SUMMON": 1.0, "ON_NORMAL_SUMMON": 0.70, "ON_SPECIAL_SUMMON": 0.45,
    "ON_PENDULUM_SUMMON": 0.35, "ON_SYNCHRO_SUMMON": 0.40,
    "ON_FUSION_SUMMON": 0.38, "ON_XYZ_SUMMON": 0.45,
    "ON_LINK_SUMMON": 0.55, "ON_RITUAL_SUMMON": 0.30,
    "ON_FLIP_SUMMON": 0.20, "ON_FLIP": 0.42,
    "ON_SPECIAL_SUMMON_ATTEMPT": 0.10,
    "ON_DESTROYED": 0.45, "ON_BATTLE_DESTROYED": 0.30,
    "ON_EFFECT_DESTROYED": 0.35, "ON_SENT_TO_GY": 0.55,
    "ON_LEAVE_FIELD": 0.70, "ON_BANISHED": 0.30,
    "ON_BANISHED_FROM_HAND": 0.22, "ON_BANISHED_FROM_GY": 0.28,
    "ON_BANISHED_FROM_HAND_GY": 0.25, "ON_BANISHED_FROM_FIELD": 0.35,
    "ON_BANISHED_FROM_DECK": 0.10, "ON_TRIBUTED": 0.25,
    "ON_RETURNED_TO_HAND": 0.15, "ON_RETURNED_TO_DECK": 0.10,
    "ON_USED_AS_MATERIAL": 0.45, "ON_ATTACK_DECLARED": 0.50,
    "ON_BATTLE_DAMAGE": 0.35, "ON_BATTLE_DESTROYED_OPPONENT_MONSTER": 0.35,
    "ON_DAMAGE_STEP": 0.20, "ON_DAMAGE_STEP_START": 0.25,
    "ON_DAMAGE_STEP_CALC": 0.10, "ON_DAMAGE_STEP_AFTER": 0.30,
    "ON_DAMAGE_STEP_END": 0.25, "ON_OTHER_CARD_ACTIVATE": 0.40,
    "ON_TARGETED": 0.30, "ON_CHAIN": 0.25, "ON_EQUIPPED": 0.28,
    "ON_EFFECT_DAMAGE": 0.35, "ON_DETACHED_AS_XYZ_MATERIAL": 0.28,
    "ON_ATTACHED_AS_XYZ_MATERIAL": 0.20,
    "ON_END_PHASE": 0.75, "ON_STANDBY_PHASE": 0.85,
    "ON_MAIN_PHASE": 0.95, "ON_BATTLE_PHASE": 0.90,
    "ON_DRAW": 0.30, "ON_DISCARD": 0.25, "ON_LP_CHANGE": 0.40,
    "PASSIVE": 1.0, "PASSIVE_SUBSTITUTE": 1.0, "ON_ANY": 1.0,
    "UNKNOWN": 0.50,
}
# 可主动触发的修正
PROACTIVE_TRIGGERS = {
    "IGNITION": 1.5, "IGNITION_FROM_HAND": 1.5, "IGNITION_FROM_PENDULUM_ZONE": 1.5,
    "ON_ACTIVATION_CONDITIONAL": 1.5, "ON_ATTACK_DECLARED": 1.5,
    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER": 1.5, "ON_DAMAGE_STEP_START": 1.5,
    "ON_DAMAGE_STEP_CALC": 1.5, "ON_DAMAGE_STEP_AFTER": 1.5, "ON_DAMAGE_STEP_END": 1.5,
    # P48-FIX-5: 被效果破坏可通过己方主动效果触发（自毁→浮游链）
    "ON_EFFECT_DESTROYED": 1.5, "ON_DESTROYED": 1.35,
    # Framework-specified exceptions:
    "ON_FLIP": 1.2,  # 不完全可控（需等待翻开）
    "ON_TRIBUTED": 1.5,  # 自身约束时才1.5，泛用0.20无修正
}
DEFAULT_PROACTIVE_CORRECTION = 1.5

# ===== CompoundTrigger 阶段存活概率 =====
PHASE_SURVIVAL: dict[str, float] = {
    "ON_END_PHASE": 0.70, "ON_STANDBY_PHASE": 0.85,
    "ON_BATTLE_PHASE": 0.90, "ON_MAIN_PHASE": 0.95,
}

# ===== TriggerConstraint 专用乘数 =====
TRIGGER_CONSTRAINT: dict[str, float] = {
    # §2.4.2 exact values
    "OPPONENT_SPELL_ACTIVATION": 0.75,
    "OPPONENT_TRAP_ACTIVATION": 0.65,
    "OPPONENT_MONSTER_EFFECT_ACTIVATION": 0.85,
    "OPPONENT_SS_EXACTLY_ONE": 0.75,
    "SUMMON_TYPE_FILTER": 0.38,  # default FUSION ratio
    "SELF_LP_LOWER": 0.80,
    "FIELD_HAS_SPECIFIC_CARD": 0.60,
    "FIELD_CONDITION": 0.85,
    "GY_HAS_ARCHETYPE_CARDTYPE": 0.70,
    "DESTROYED_BY_ARCHETYPE_EFFECT": 0.40,
    # P47-SYSFIX-GAP7: 复合场上条件——要求特定卡片类型+数量
    "FIELD_CONDITION_CARDTYPE_COUNT": 0.55,  # 如"融合怪兽2只以上" → 0.55（比通用0.85更严）
    "SELF_IN_GY": 0.85,
    "SELF_IN_BANISH": 0.80,
    "SELF_IN_MONSTER_ZONE": 0.92,
    "SELF_MONSTER_IN_BATTLE": 0.90,
    "EXCLUDES_SELF_AS_PARTICIPANT": 0.92,
    # composite: 0.90 * 0.92 * 0.90 = 0.745
    "SELF_MONSTER_AND_EXCLUDES_SELF": 0.745,
    "OPPONENT_TURN": 0.70,
    "OWN_TURN": 0.80,
    "BATTLE_OPPONENT_ATK_RANGE": 0.85,
    "GENERIC_TRIGGER_CONSTRAINT": 0.85,
}

# ===== ATK/DEF归一化 =====
ATK_NORM = [
    (3000, None, 3.0), (2500, 2999, 2.2), (2000, 2499, 1.5),
    (1600, 1999, 0.7), (1400, 1599, 0.50), (1300, 1399, 0.40),
    (1100, 1299, 0.30), (1000, 1099, 0.22), (500, 999, 0.12), (0, 499, 0.0),
]
DEF_NORM = [
    (2500, None, 2.0), (2000, 2499, 1.2), (1500, 1999, 0.6),
    (1000, 1499, 0.2), (500, 999, 0.05), (0, 499, 0.0),
]
LEVEL_NORM = {1: 0.5, 2: 0.3, 3: 0.8, 4: 0.8, 5: 0.5, 6: 0.5, 7: 0.4, 8: 0.4}

# 同等级ATK/DEF期望中位数
STAT_EXPECT = {
    1: (300, 300), 2: (800, 700), 3: (1200, 1100), 4: (1700, 1400),
    5: (2000, 1700), 6: (2200, 1900), 7: (2500, 2100), 8: (2800, 2500),
    9: (2900, 2600), 10: (3200, 2800), 11: (3500, 3000), 12: (4000, 3500),
}

# ===== 原子效果基准价值（每张/每次） =====
ATOM_BASE_VALUES: dict[str, float] = {
    "DRAW_PURE": 1.0, "SEARCH_EXACT_NAME": 1.5, "SEARCH_ARCHETYPE": 1.8,
    "SEARCH_RACE": 1.3, "SEARCH_ATTRIBUTE": 1.3, "SEARCH_LEVEL": 1.2,
    "SEARCH_ATK_DEF": 1.0, "SEARCH_ANY_MONSTER": 1.5,
    "SEARCH_BY_MONSTER_CARD_TYPE": 1.55, "SEARCH_ANY_CARD": 1.6,
    "MILL_DECK_EXACT": 1.5, "MILL_DECK_RANGE": 1.2, "MILL_DECK_TOP": 0.6,
    "MILL_HAND": 0.3, "MILL_OPPONENT_DECK": 1.8,
    "RECOVER_TO_HAND": 1.5, "RECOVER_TO_FIELD": 2.0, "RECOVER_TO_DECK": 0.8,
    "RECOVER_TO_EXTRA": 1.0, "RECOVER_BANISH_TO_GY": 1.2,
    "SS_FROM_DECK": 2.5, "SS_FROM_GY": 2.0, "SS_FROM_BANISH": 1.8,
    "SS_FROM_HAND": 1.0, "SS_FROM_EXTRA_DECK": 2.2,
    "SS_SELF_FROM_HAND": 0.8, "SS_SELF_FROM_GY": 1.5,
    "SS_SELF_FROM_HAND_GY": 1.5, "SS_SELF_FROM_BANISH": 1.8,
    "SS_SELF_FROM_PENDULUM_ZONE": 1.1, "SS_TOKEN": 1.3,
    "FUSION_SUMMON": 1.8, "SYNCHRO_SUMMON": 1.8, "XYZ_SUMMON": 2.0,
    "LINK_SUMMON": 1.8, "SS_RITUAL_FROM_HAND": 1.8,
    "SS_RITUAL_FROM_HAND_NO_SPELL": 2.0, "SS_RITUAL_FROM_DECK": 2.2,
    "DESTROY": 2.0, "DESTROY_MASS": 3.5,  # P47-SYSFIX: 全体破坏独立类型
    "BANISH": 2.5, "BANISH_FACEDOWN": 3.2,
    "BOUNCE": 1.5, "BOUNCE_MASS": 3.2,  # P47-SYSFIX: 全体弹回独立类型
    "SELF_RETURN_TO_HAND": -2.5,
    "SPIN": 1.8, "SPIN_TO_BOTTOM": 1.9, "SEND_TO_GY": 2.0, "TRIBUTE": 2.5,
    "TAKE_CONTROL_FROM_OPPONENT": 2.5, "GIVE_CONTROL_TO_OPPONENT": -0.5,
    "EQUIP_OPPONENT": 1.5, "EQUIP_FROM_FIELD_TO_SELF": 1.0,
    "EQUIP_TRANSFER": 1.5, "SET_IN_SLOT": 1.2,
    "PLACE_FROM_DECK": 2.2, "PLACE_FROM_GY": 2.0, "PLACE_FROM_HAND": 1.5,
    "NEGATE_EFFECT_AND_DESTROY": 3.5, "NEGATE_ACTIVATION_AND_DESTROY": 4.0,
    "NEGATE_EFFECT_ONLY": 2.5, "NEGATE_EFFECT_PERMANENTLY": 3.0,
    "NEGATE_SUMMON": 3.5, "NEGATE_ATTACK": 1.5,
    "LOCK_SEARCH_DECK": 2.5, "LOCK_SS_FROM_DECK": 2.5,
    "LOCK_SS_FROM_EXTRA": 3.0, "LOCK_SS_FROM_GY": 2.0,
    "LOCK_DECK_TO_GY": 2.0, "LOCK_ACTIVATE_SPELL": 2.0,
    "LOCK_ACTIVATE_TRAP": 2.0, "LOCK_ACTIVATE_SPELL_TRAP": 3.0,
    "DESTROY_SUBSTITUTE": 1.8, "TRIBUTE_SUBSTITUTE_DOUBLE": 1.2,
    # P47-SYSFIX-GAP1: 授予型保护的增强base——光环保护比自身保护价值更高
    "BATTLE_DESTROY_IMMUNE_AURA": 2.2,  # 授予战破免疫的光环效果
    "EFFECT_DESTROY_IMMUNE_AURA": 3.0,  # 授予效果破坏免疫的光环效果
    "TARGET_IMMUNE_AURA": 2.5,  # 授予取对象免疫的光环效果
    "MATERIAL_ROLE_FLEX": 1.3,
    "ATK_GAIN": 0.4, "ATK_GAIN_WHILE_ON_FIELD": 0.38,
    "ATK_GAIN_TEMPORARY": 0.28, "DEF_GAIN": 0.3,
    "LP_DAMAGE": 0.5, "LP_RECOVER": 0.3, "LP_DAMAGE_EQUAL_TO_ATK": 1.0,
    "SELF_LP_DAMAGE": -0.3,
    "COUNTER_PLACE": 0.3, "CHANGE_BATTLE_POSITION": 0.8,
    "TARGET_IMMUNE": 1.5, "TARGET_IMMUNE_CANNOT_BE_TARGETED": 1.6,
    "EFFECT_DESTROY_IMMUNE": 2.0, "BATTLE_DESTROY_IMMUNE": 1.2,
    "UNAFFECTED_BY_SPECIFIC_CARD": 2.0, "TRIBUTE_IMMUNE": 1.5,
    "ANTI_CHAIN": 3.5, "NAME_CHANGE": 1.0,
    "SELF_RETURN_TO_HAND": -2.5,
    "ATTACK_LOCK_TARGET": 1.2,
    "PLACE_FROM_DECK": 2.2, "PLACE_FROM_GY": 2.0, "PLACE_FROM_HAND": 1.5,
    "EQUIP_FROM_FIELD_TO_SELF": 1.0, "EQUIP_TRANSFER": 1.5,
    "ANTI_CHAIN": 3.5, "CHANGE_BATTLE_POSITION": 0.8,
    "COUNTER_PLACE": 0.3, "LEVEL_CHANGE": 0.5,
    "MULTI_ATTACK": 1.5, "DIRECT_ATTACK": 1.0, "PIERCING_DAMAGE": 0.5,
    # 新增子类型
    "MILL_DECK_EXACT": 1.5, "MILL_DECK_RANGE": 1.2, "SEARCH_MULTI": 1.6,
    "ATTRIBUTE_GRANT": 0.4, "RACE_GRANT": 0.4,
    "CANNOT_BE_ATTACK_TARGET": 0.8, "LP_DAMAGE_EFFECT": 0.5,
    "RECOVER_BANISH_TO_GY": 1.2, "NEGATE_EFFECT_PERMANENTLY": 3.0,
    "DESTROY_MULTI": 2.0,
    # P45-GAP-VARCOST
    "COST_TRIBUTE_VARIABLE_EXPECTED": 1.5,
}
# P45-GAP-VARCOST: 可变费用估算函数
def estimate_variable_cost(text: str, cost_type: str) -> float:
    m = re.search(r'(?:最多|至多)(\d+)只', text)
    if m: return int(m.group(1)) * 0.6  # '最多N' → 期望0.6N
    m = re.search(r'(\d+)只以上', text)
    if m: return int(m.group(1)) + 0.5  # 'N只以上' → 期望N+0.5
    return 2.0  # 默认


# ===== 自肃扣分 =====
SELF_LOCK_PENALTIES: dict[str, float] = {
    "LOCK_NO_SS_AT_ALL": -4.0, "LOCK_NO_SS_FROM_DECK": -1.5,
    "LOCK_NO_SS_FROM_EXTRA": -2.0, "LOCK_NO_SS_FROM_GY": -1.0,
    "LOCK_NO_SS_FROM_HAND": -1.2, "LOCK_NO_NORMAL_SUMMON": -1.5,
    "LOCK_NO_MONSTER_EFFECT": -2.5, "LOCK_NO_SPELL_TRAP": -1.5,
    "LOCK_NO_ATTACK": -1.0, "LOCK_ONLY_ARCHETYPE_SS": -0.5,
    "LOCK_SYNCHRO_ONLY": -0.8,
}
DURATION_MODIFIERS: dict[str, float] = {
    "PERMANENT": 1.0, "THIS_TURN": 0.35,
    "WHILE_ON_FIELD": 0.60, "POST_ACTIVATION": 0.50,
}

# ICP缩放：将raw contribution映射到0~10
ICP_SCALE_FACTOR = 0.6

# §9.6: 同名卡1回合1次 expected uses
def expected_uses_per_turn(freq: str, copies_in_deck: int, recovery_count: int) -> float:
    if freq in ('HARD_OPT_CARDNAME','HARD_OPT_PER_EFFECT'): return 1.0
    if freq == 'SOFT_OPT': return min(copies_in_deck, 1.0 + 0.3 * recovery_count / 10)
    if freq == 'CHOOSE_ONE_PER_TURN': return 1.0
    return min(copies_in_deck, 2.0)

# §9.7: ATK/DEF='?' 处理
def resolve_unknown_atk(atk: int | None, effect_text: str) -> int:
    if atk is not None: return atk
    m = re.search(r'攻击力[变成|变为|是](\d+)', effect_text)
    if m: return int(m.group(1))
    m = re.search(r'攻击力[·･]守备力[变成|变为|是].{0,10}(\d+)', effect_text)
    if m: return int(m.group(1))
    return 1500  # 全局中位数

def clamp(value: float, lo: float = 0.0, hi: float = 10.0) -> float:
    return max(lo, min(hi, value))

# ===== 附录A: 三语正则库 ===== 
REGEX_ZH = {
    'DRAW': r'(?:从(?:自己)?卡组)?(?:抽|抽出|抽取)(\d+)张',
    'SEARCH': r'(?:从卡组).{0,15}(?:加入手卡)',
    'SPECIAL_SUMMON': r'特殊召唤',
    'DESTROY': r'破坏(?!.*无效)',
    'BANISH': r'除外(?!.*无效)',
    'BANISH_FACEDOWN': r'里侧表示除外',
    'NEGATE_EFFECT': r'(?:无效|不能发动)',
    'SEND_TO_GY': r'送去墓地',
    'TRIBUTE': r'解放',
    'RETURN_HAND': r'回到手卡',
    'RETURN_DECK': r'(?:回到卡组|返回卡组)',
    'DISCARD': r'丢弃',
    'DRAW_UNTIL': r'直到手卡变成(\d+)张.*抽',
    'DRAW_DISCARD': r'抽(\d+)张.*(?:丢弃|舍弃)(\d+)张',
    'SEARCH_FROM_DECK': r'从卡组.{0,20}加入手卡',
    'SS_FROM_DECK': r'从(?:自己)?卡组.{0,20}特殊召唤',
    'SS_FROM_GY': r'从(?:自己)?墓地.{0,20}特殊召唤',
    'MILL': r'从卡组.{0,20}(?:送去墓地|送入墓地)',
    'NEGATE_SUMMON': r'(?:那次|这个)(?:特殊召唤|召唤)无效.{0,10}破坏',
    'LOCK_SEARCH': r'不能从卡组把卡加入手卡',
    'LOCK_SS_DECK': r'不能从卡组特殊召唤',
    'LOCK_SS_EXTRA': r'不能从额外卡组特殊召唤',
    'LOCK_SS_GY': r'不能从墓地特殊召唤',
    'TARGET_IMMUNE': r'不会成为(?:效果)?的?对象',
    'DESTROY_IMMUNE': r'不会被(?:效果)?破坏',
    'HARD_OPT': r'这个卡名的效果1回合只能使用1次',
    'HARD_OPT_PER_EFFECT': r'这个卡名的[①-⑳]+效果1回合各能使用1次',
    'QUICK_EFFECT': r'(?:对方回合也能发动|自己·对方回合)',
    'HAND_ACTIVATION': r'从手卡.{0,10}(?:丢弃|送去墓地).{0,20}才能发动',
    'COST_TRIBUTE': r'(?:把自己场上|把(?:自己|对方)场上)(\d+)只怪兽解放',
    'COST_DISCARD': r'从手卡(?:把|将)(\d+)张卡?丢弃',
    'COST_LP': r'支付(\d+)基本分',
    'COST_DETACH': r'(?:把超量素材取除|把这张卡的超量素材)',
    'CHOOSE_ONE': r'从以下效果(?:选择|选)(\d+)个(?:发动|适用)',
    'PASSIVE': r'(?:只要|若).{0,40}(?:存在|限)',
    'FLIP': r'^反转[：:]',
    'SUMMON_RULE': r'(?:才能从额外卡组特殊召唤|不能通常召唤.{0,20}必须用)',
    'RITUAL_CONDITION': r'「[^」]+」降临',
    'NAME_TREATED': r'(?:这张卡的)?卡名(?:只要在[^存]*存在)?当作「([^」]+)」使用',
    'ARCHETYPE_RULE': r'(?:在)?规则上也当作「([^」]+)」卡使用',
    # 空间/区域
    'LINKED_ZONE': r'(?:作为)?这张卡所连接区(?:的(?:自己|对方)场上)?',
    'LINK_ARROW_POINTS': r'这张卡的连接端',
    'SAME_COLUMN': r'(?:和|与)这张卡相同纵列',
    'ADJACENT_ZONE': r'相邻(?:的)?区域',
    'MAIN_MONSTER_ZONE': r'(?:主要|主)怪兽(?:卡)?区域',
    'EXTRA_MONSTER_ZONE': r'额外怪兽(?:卡)?区域',
    'PENDULUM_ZONE': r'灵摆(?:卡)?区域',
    # 宣言
    'DECLARATION_CHOICE': r'宣言.{0,5}(?:卡|属性|种族|等级)',
    # 封锁双方
    'LOCK_BOTH_SS': r'双方不能把怪兽特殊召唤',
    'LOCK_BOTH_SEARCH': r'双方不能从卡组把卡加入手卡',
    # 永续攻击封锁
    'LOCK_ATTACK_WHILE_ON_FIELD': r'(?:只要|若)这张卡在场上.{0,30}不能攻击',
    # NAME_CHANGE 宣言
    'NAME_CHANGE_DECLARE': r'宣言1个.{0,10}卡名.{0,10}当作.{0,10}同名卡使用',
    # summons origin
    'RITUAL_SUMMONED': r'仪式召唤的这张卡',
    'FUSION_SUMMONED': r'融合召唤的这张卡',
    'SYNCHRO_SUMMONED': r'同调召唤的这张卡',
    'XYZ_SUMMONED': r'超量召唤的这张卡',
    'LINK_SUMMONED': r'链接召唤的这张卡',
    'NORMAL_SUMMONED': r'通常召唤的这张卡',
    # material conditions
    'ALL_RITUAL_MATERIAL': r'只使用仪式怪兽作仪式召唤',
    'ALL_NORMAL_MATERIAL': r'只使用通常怪兽作仪式召唤',
    'ALL_EFFECT_MATERIAL': r'只使用效果怪兽作仪式召唤',
    'ALL_ARCHETYPE_MATERIAL': r'只使用「([^」]+)」怪兽作(?:仪式|融合|同调)召唤',
    # scope filter patterns
    'SCOPE_RITUAL': r'(?:自己场|场上)的仪式怪兽',
    'SCOPE_FUSION': r'(?:自己场|场上)的融合怪兽',
    'SCOPE_SYNCHRO': r'(?:自己场|场上)的同调怪兽',
    'SCOPE_XYZ': r'(?:自己场|场上)的超量怪兽',
    'SCOPE_LINK': r'(?:自己场|场上)的链接怪兽',
    # more timing
    'TURN_END': r'直到回合结束时',
    'THIS_TURN': r'这个回合',
    'WHILE_ON_FIELD': r'只要这张卡在场上存在',
    'POST_ACTIVATION': r'这个效果的发动后',
    # 附录A 完整补充: 素材行, link素材, 同调素材
    'LINK_MATERIAL_LINE': r'^(?:.{0,20}族)?(?:.{0,20}属性)?(?:「[^」]+」)?(?:.{0,10}以外的)?怪兽(\d+)只',
    'SYNCHRO_MATERIAL_LINE': r'^(?:.{0,20}族)?(?:.{0,20}属性)?调整[＋+].+',
    'FUSION_MATERIAL_LINE': r'^「([^」]+)」怪兽[＋+×].+',
    'XYZ_MATERIAL_LINE': r'^(\d+)星(?:「[^」]+」)?(?:通常)?怪兽×?(\d+)',
    # 关系性约束
    'RELATION_SAME_RACE': r'相同种族',
    'RELATION_DIFFERENT_ATTRIBUTE': r'属性不同',
    'RELATION_SAME_ATTRIBUTE': r'属性相同|相同属性',
    'RELATION_DIFFERENT_RACE': r'种族不同',
    'RELATION_DIFFERENT_NAME': r'卡名不同',
    'RELATION_SAME_LEVEL': r'等级相同|相同等级',
    'RELATION_LEVEL_SUM': r'等级合计(\d+)',
    # 守备表示特召
    'SS_DEFENSE': r'守备表示特殊召唤',
    'SS_FACEDOWN_DEFENSE': r'里侧守备表示特殊召唤',
    'SS_ATTACK': r'攻击表示特殊召唤',
    # 取对象免疫精细
    'TARGET_IMMUNE_CANNOT': r'不能把.{0,20}作为(?:效果)?的?对象',
    'TARGET_IMMUNE_NOT_BECOME': r'不会成为(?:效果)?的?对象',
    # 控制权转移方向
    'TAKE_CONTROL': r'(?:选择|选)对方场上.{0,10}得到(?:那个)?控制权',
    'GIVE_CONTROL': r'(?:自己场上).{0,10}控制权移给对方',
    # 全部怪兽
    'SELF_ALL_MONSTERS': r'自己场上(?:的全部怪兽|所有怪兽)',
    'OPPONENT_ALL_MONSTERS': r'对方场上(?:的全部怪兽|所有怪兽)',
    'ALL_CARDS_ON_FIELD': r'场上(?:的全部卡|所有卡)',
    # 条件式起动
    'CONDITIONAL_IGNITION_HAND': r'这张卡在(?:手卡|手牌).{0,10}存在.{0,10}才能发动',
    'CONDITIONAL_IGNITION_GY': r'这张卡在墓地.{0,10}存在.{0,10}才能发动',
    'CONDITIONAL_IGNITION_HAND_GY': r'这张卡在手卡·墓地存在.{0,10}才能发动',
    'CONDITIONAL_IGNITION_BANISH': r'这张卡在除外(?:状态)?.{0,10}存在.{0,10}才能发动',
    # '各' AND来源
    'SOURCE_AND_EACH': r'从.{0,30}各.{0,5}(?:把|将)',
    # 属性/种族赋予
    'ATTRIBUTE_BECOMES': r'(?:这张卡的)?属性(?:也?)(?:变成|变为|当作|也当作|视为)([光暗地水炎风神])属性',
    'RACE_BECOMES': r'(?:这张卡的)?种族(?:也?)(?:变成|变为|当作|也当作|视为)',
    # LINK互相连接
    'MUTUAL_LINK': r'互相连接(?:状态)?',
    'EXTRA_LINK': r'额外连接(?:状态)?',
}

REGEX_EN = {
    'DRAW': r'draw (\d+) card',
    'SEARCH': r'add.*from.*[Dd]eck.*to.*hand',
    'SPECIAL_SUMMON': r'[Ss]pecial [Ss]ummon',
    'DESTROY': r'destroy(?!.*negate)',
    'BANISH': r'banish(?!.*negate)',
    'BANISH_FACEDOWN': r'banish face-down',
    'NEGATE_EFFECT': r'(?:negate|void)',
    'SEND_TO_GY': r'send.*to.*[Gg]raveyard',
    'TRIBUTE': r'[Tt]ribute',
    'RETURN_HAND': r'return.*to.*hand',
    'RETURN_DECK': r'return.*to.*[Dd]eck',
    'DISCARD': r'discard',
    'HARD_OPT': r'[Yy]ou can only use (?:this|each) effect.*once per turn',
    'QUICK_EFFECT': r'[Qq]uick [Ee]ffect',
    'DRAW_UNTIL': r'until.*hand.*draw',
    'DRAW_DISCARD': r'draw.*discard',
    'SEARCH_FROM_DECK': r'add.*from.*[Dd]eck.*to.*hand',
    'SS_FROM_DECK': r'[Ss]pecial [Ss]ummon.*from.*[Dd]eck',
    'SS_FROM_GY': r'[Ss]pecial [Ss]ummon.*from.*[Gg]raveyard',
    'NEGATE_SUMMON': r'[Nn]egate.*[Ss]ummon.*destroy',
    'NEGATE_ACTIVATION': r'[Nn]egate.*activation.*destroy',
    'LOCK_SEARCH': r'cannot add.*from [Dd]eck to hand',
    'LOCK_SS': r'cannot [Ss]pecial [Ss]ummon',
    'TARGET_IMMUNE': r'cannot be targeted',
    'DESTROY_IMMUNE': r'cannot be destroyed',
    'BATTLE_IMMUNE': r'cannot be destroyed by battle',
    'EFFECT_IMMUNE': r'unaffected by.*effects',
    'HARD_OPT_PER_EFFECT': r'[Yy]ou can only use each effect.*once per turn',
    'HAND_ACTIVATION': r'[Dd]iscard.*from.*hand.*[Aa]ctivate',
    'COST_TRIBUTE': r'[Tt]ribute (\d+) monster',
    'COST_DISCARD': r'[Dd]iscard (\d+) card',
    'COST_LP': r'[Pp]ay (\d+) LP',
    'CHOOSE_ONE': r'[Aa]ctivate (\d+) of the following effects',
    'PASSIVE': r'[Ww]hile.*on the field',
    'FLIP': r'^FLIP:',
    'RITUAL_CONDITION': r'[Rr]itual [Ss]ummon.*using',
    'NAME_TREATED': r'name.*treated as',
    'IGNORING_CONDITIONS': r'ignoring (?:its|their) [Ss]ummoning conditions',
    'FACEDOWN_BANISH': r'banish face-down',
    'SEND_TO_GY_EFFECT': r'send.*to.*[Gg]raveyard',
    'RETURN_TO_DECK': r'return.*to.*[Dd]eck',
    'RETURN_TO_HAND': r'return.*to.*hand',
    'PIERCING': r'piercing',
    'DIRECT_ATTACK': r'attack directly',
    'MULTI_ATTACK': r'attack.*twice|make.*second attack',
    'SPIN_BOTTOM': r'bottom of.*[Dd]eck',
    'EQUIP_ABSORB': r'equip.*to this card',
    'CONTROL_TAKE': r'take control of',
    'CONTROL_GIVE': r'give control of',
    'CANNOT_ATTACK': r'cannot attack',
    'CANNOT_DIRECT_ATTACK': r'cannot attack directly',
    'ALL_MONSTERS': r'all monsters',
    'ALL_CARDS': r'all cards',
    'BOTH_PLAYERS': r'both players',
    'ONCE_PER_TURN': r'once per turn',
    'UNTIL_END': r'until.*[Ee]nd.*[Pp]hase',
    'FOR_THE_REST': r'for the rest of this turn',
}

REGEX_JP = {
    'DRAW': r'カードを(\d+)枚ドロー',
    'SEARCH': r'デッキから.{0,20}手札に加える',
    'SPECIAL_SUMMON': r'特殊召喚',
    'DESTROY': r'破壊する',
    'BANISH': r'除外する',
    'HARD_OPT': r'このカード名の効果は1ターンに1度しか使用できない',
    'DRAW': r'カードを(\d+)枚ドロー',
    'SEARCH': r'デッキから.{0,20}手札に加える',
    'SPECIAL_SUMMON': r'特殊召喚',
    'DESTROY': r'破壊する',
    'BANISH': r'除外する',
    'BANISH_FACEDOWN': r'裏側表示で除外する',
    'NEGATE': r'無効',
    'SEND_TO_GY': r'墓地へ送る',
    'TRIBUTE': r'リリース',
    'RETURN_HAND': r'手札に戻す',
    'RETURN_DECK': r'デッキに戻す',
    'DISCARD': r'捨てる',
    'TARGET_IMMUNE': r'対象にならない',
    'DESTROY_IMMUNE': r'破壊されない',
    'BATTLE_IMMUNE': r'戦闘では破壊されない',
    'UNAFFECTED': r'受けない',
    'QUICK_EFFECT': r'相手ターンでも発動できる',
    'HAND_ACTIVATION': r'手札から捨てて発動',
    'COST_TRIBUTE': r'(\d+)体をリリース',
    'COST_DISCARD': r'手札を(\d+)枚捨てる',
    'COST_LP': r'(\d+)ライフを支払う',
    'HARD_OPT_PER_EFFECT': r'このカード名の(?:①②③)?効果はそれぞれ1ターンに1度',
    'CHOOSE_ONE': r'以下の効果から(\d+)つを選択',
    'PASSIVE': r'このカードがフィールドに存在する限り',
    'FLIP': r'^リバース[:：]',
    'SUMMON_RULE': r'このカードは通常召喚できない',
    'RITUAL_CONDITION': r'「[^」]+」により降臨',
    'IGNORING_CONDITIONS': r'召喚条件を無見して',
    'FACEDOWN_BANISH': r'裏側表示で除外する',
    'PIERCING': r'貫通',
    'DIRECT_ATTACK': r'直接攻撃',
    'MULTI_ATTACK': r'(\d+)回攻撃',
    'CANNOT_ATTACK': r'攻撃できない',
    'ONCE_PER_TURN_DECL': r'1ターンに1度',
    'BOTH_PLAYERS': r'お互い',
    'OPPONENT_ONLY': r'相手',
}

def get_regex(lang: str, key: str) -> str:
    return {'zh': REGEX_ZH, 'en': REGEX_EN, 'jp': REGEX_JP}.get(lang, {}).get(key, '')

# §6.4: 概率期望阈值
ZERO_SELF_RESTRICTION_THRESHOLD = 0.70
DEFAULT_HANDTRAP_RATE = 0.30
DEFAULT_BOARD_BREAKER_RATE = 0.25
MONSTER_AVERAGE_FIELD_TURNS = 2
AVERAGE_DUEL_TURNS = 6
OPPONENT_REMOVAL_EXPECTED_TURN = 2
MONSTER_NATURAL_SURVIVAL = 0.3

# §9.2: 各离场方式概率估算
LEAVE_FIELD_PROB = {
    'EFFECT_DESTROY_SEND_BANISH': 0.65,  # 对手2~3回合内有去除
    'BATTLE_DESTROY_LOW_ATK': 0.5,        # ATK < 2000
    'BATTLE_DESTROY_HIGH_ATK': 0.1,       # ATK >= 3000
    'USED_AS_MATERIAL_COMBO': 0.5,        # Combo型卡组
    'USED_AS_MATERIAL_CONTROL': 0.1,      # Control型卡组
    'WHEN_MISS_TIMING_RATE': 0.4,         # '时'卡时点概率
}

# Complete ATOM_BASE_VALUES with remaining types from framework §3.2.1
ATOM_BASE_VALUES.update({
    'SHUFFLE_INTO_DECK': 0.5,
    'CONFIRM_DECK_TOP': 0.2,
    'DESTROY_MULTI': 2.0,
    'ATTRIBUTE_GRANT': 0.4,
    'RACE_GRANT': 0.4,
    'CANNOT_BE_ATTACK_TARGET': 0.8,
    'LP_DAMAGE_EFFECT': 0.5,
    'GIVE_CONTROL_TO_OPPONENT': -0.5,
    'SET_IN_SLOT': 1.2,
    'DRAW_AND_REVEAL': 1.0, 'DRAW_THEN_DISCARD': 0.8,
    'OPPONENT_DRAW': -0.3, 'BOTH_DRAW': 0.5, 'PER_TURN_DRAW': 1.5,
    'TRIGGER_DRAW': 0.8, 'SELECT_ADD_TO_HAND': 1.0,
    'DECK_SHUFFLE': 0.1, 'UNAFFECTED_BY_EFFECTS': 3.0,
    'EXTRA_ATTACK': 1.5,
})

def lookup_norm(table: list[tuple], val: int | None) -> float:
    if val is None: return 0.0
    for lo, hi, v in table:
        if val >= lo and (hi is None or val <= hi):
            return v
    return 0.0
