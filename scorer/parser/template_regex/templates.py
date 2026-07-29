"""templates — 由 template_regex.py 拆出"""

import re
from dataclasses import dataclass, field

@dataclass
class RegexTemplate:
    """OCG标准措辞模板定义"""
    template_id: str          # 模板ID，如 FREQ_LAUNCH_001
    category: str             # 语义类别，如 "frequency", "choose_one", "cost", "rider"
    template: str             # 标准措辞模板，含占位符 {NAME} {N} {选择|选} 等
    known_variants: list[str] = field(default_factory=list)  # 已知变体列表
    target_output: str = ""   # 解析目标（如枚举值、数据结构）
    priority: str = "中"      # "高" / "中" / "低"


# ===== 主模板注册表 =====
# 从文档 §2.0 逐条映射


TEMPLATES: list[RegexTemplate] = [
    # ── 频率声明模板 ──
    RegexTemplate(
        "FREQ_LAUNCH_001", "frequency",
        "「{NAME}」在1回合只能发动1张",
        [], "HARD_OPT_CARDNAME_VARIANT_LAUNCH", "高"
    ),
    RegexTemplate(
        "FREQ_LAUNCH_002", "frequency",
        "这个卡名的卡在1回合只能发动1张",
        ["这张卡名的卡1回合只能发动1张"],
        "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF", "高"
    ),
    RegexTemplate(
        "FREQ_CARDNAME_001", "frequency",
        "这个卡名的效果1回合只能使用1次",
        [], "HARD_OPT_CARDNAME", "高"
    ),
    RegexTemplate(
        "FREQ_PER_EFFECT_001", "frequency",
        "这个卡名的{EFFECT_IDS}效果1回合各能使用1次",
        ["1回合可以各使用1次"], "HARD_OPT_PER_EFFECT", "高"
    ),
    RegexTemplate(
        "FREQ_PER_EFFECT_THAT_001", "frequency",
        "那个效果1回合只能使用1次",
        ["那些效果各自1回合1次"], "HARD_OPT_PER_EFFECT_SINGLE", "高"
    ),
    RegexTemplate(
        "FREQ_CHOOSE_001", "frequency",
        "1回合1次，从以下效果{选择|选}{N}个{发动|适用}",
        ["无'1回合1次'时文本兜底"], "CHOOSE_ONE_PER_TURN", "高"
    ),
    RegexTemplate(
        "FREQ_SUMMON_001", "frequency",
        "「{NAME}」1回合只能有1次特殊召唤",
        ["自己对「{NAME}」1回合只能有1次特殊召唤"], "SUMMON_FREQ_HARD_OPT_PER_TURN", "高"
    ),
    # ── 触发条件模板 ──
    RegexTemplate(
        "TRIG_BATTLE_DESTROYED_OTHER_001", "trigger",
        "{SCOPE}怪兽的战斗让怪兽被破坏时/场合",
        ["{SCOPE}怪兽战斗破坏怪兽时/场合"], "ON_BATTLE_DESTROYED_MONSTER_ALL", "中"
    ),
    RegexTemplate(
        "TRIG_BATTLE_DESTROYED_ARCH_001", "trigger",
        "自己的「{ARCHETYPE}」怪兽的战斗让怪兽被破坏时/场合",
        ["自己的「{ARCHETYPE}」怪兽战斗破坏怪兽时/场合"], "ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER", "中"
    ),
    # ── CHOOSE_ONE模板 ──
    RegexTemplate(
        "CHOOSE_001", "choose_one",
        "从以下效果{选择|选}{N}个{发动|适用}",
        [], "CHOOSE_ONE", "高"
    ),
    RegexTemplate(
        "CHOOSE_UPGRADE_001", "choose_one",
        "{COST_DESC}来发动的场合，可以选{两方|N方}适用",
        [], "ConditionalChoiceUpgrade", "中"
    ),
    # ── 可选替代费用 ──
    RegexTemplate(
        "OPT_COST_001", "cost",
        "这张卡也能{把自己...}{解放|送去墓地|除外}来发动",
        ["也能通过...来发动"], "OptionalAlternativeActivationCost", "中"
    ),
    # ── 自我伤害 ──
    RegexTemplate(
        "SELF_DAMAGE_001", "atom",
        "自己受到{N}伤害",
        ["自己受到{N}点伤害"], "SELF_LP_DAMAGE", "中"
    ),
    # ── 不能直接攻击 ──
    RegexTemplate(
        "RIDER_DIRECT_001", "rider",
        "{这个|此}效果特殊召唤的怪兽不能直接攻击",
        [], "RIDER_CANNOT_DIRECT_ATTACK", "中"
    ),
    RegexTemplate(
        "RIDER_ATTACK_001", "rider",
        "{这个|此}效果特殊召唤的怪兽不能攻击(?!.*直接)",
        [], "RIDER_CANNOT_ATTACK", "中"
    ),
    # ── ●bullet模板 ──
    RegexTemplate(
        "BULLET_CHOOSE_001", "bullet",
        r'\n●(?P<content>.+?)(?=\n●|\n(?:\d+[．.：:]|$))',
        [], "bullet_item", "高"
    ),
    RegexTemplate(
        "BULLET_COND_001", "choose_one",
        "●{N}张以上：{EFFECT}",
        [], "ConditionalAtomGroup", "高"
    ),
    # ── 旧卡cost/effect边界模板 ──
    RegexTemplate(
        "LEGACY_COST_001", "cost",
        "{COST_ACTION}。{EFFECT_RESULT}。{FREQ_DECL}",
        ["{COST_ACTION}，{EFFECT_RESULT}"], "COST_EFFECT_BOUNDARY", "低"
    ),
    RegexTemplate(
        "LEGACY_COST_VERB_001", "cost",
        "把自己场上存在的{NUM}张{SCOPE}送去墓地",
        ["把自己{SCOPE}解放", "丢弃{NUM}张手卡", "把自己{SCOPE}除外"],
        "COST_VERB_PATTERN", "低"
    ),
    RegexTemplate(
        "LEGACY_FREQ_END_001", "cost",
        "这个效果1回合可以使用最多{N}次",
        ["这个效果1回合只能使用1次", "这个效果1回合1次"], "FREQUENCY_RESTRICTION_EXTRACT", "低"
    ),
    # ── 自肃模板 ──
    RegexTemplate(
        "SELF_LOCK_POST_ACTIVATION_001", "rider",
        "这个效果的发动后，直到回合结束时不是{ATTR}属性怪兽不能特殊召唤",
        ["这个效果的发动后...不是...怪兽不能特殊召唤"],
        "POST_ACTIVATION_SELF_LOCK", "中"
    ),
]


# ===== RegexGenerator类（P46-ARCH-1） =====
