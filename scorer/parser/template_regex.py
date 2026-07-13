"""
parser/template_regex.py — OCG标准措辞模板表驱动正则生成（P52-ARCH-5/P46-ARCH-1）

§2.0 规范：所有效果文本解析的关键正则应从此模板表**生成**，而非手写。
新增文本变体只需在表中加一行。
"""

import re
from dataclasses import dataclass, field


@dataclass
class RegexTemplate:
    """OCG标准措辞模板定义"""
    template_id: str          # 模板ID，如 FREQ_LAUNCH_001
    category: str             # 语义类别，如 "频率-魔陷发动"
    template: str             # 标准措辞模板，含占位符 {NAME} {N} {选择|选} 等
    known_variants: list[str] = field(default_factory=list)  # 已知变体列表
    parse_target: str = ""    # 解析目标描述
    priority: int = 50        # 优先级（数字越小越优先）


# ===== 主模板注册表 =====
# 从文档 §2.0 逐条映射
TEMPLATES: list[RegexTemplate] = [
    # ── 频率声明模板 ──
    RegexTemplate(
        "FREQ_LAUNCH_001", "频率-魔陷发动",
        "「{NAME}」在1回合只能发动1张",
        [], "→ HARD_OPT_CARDNAME_VARIANT_LAUNCH", 10
    ),
    RegexTemplate(
        "FREQ_LAUNCH_002", "频率-魔陷自指",
        "这个卡名的卡在1回合只能发动1张",
        ["这张卡名的卡1回合只能发动1张"], "→ HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF", 10
    ),
    RegexTemplate(
        "FREQ_CARDNAME_001", "频率-怪兽效果",
        "这个卡名的效果1回合只能使用1次",
        [], "→ HARD_OPT_CARDNAME", 10
    ),
    RegexTemplate(
        "FREQ_PER_EFFECT_001", "频率-各效果独立",
        "这个卡名的{EFFECT_IDS}效果1回合各能使用1次",
        ["1回合可以各使用1次"], "→ HARD_OPT_PER_EFFECT", 10
    ),
    RegexTemplate(
        "FREQ_PER_EFFECT_THAT_001", "频率-那个效果",
        "那个效果1回合只能使用1次",
        ["那些效果各自1回合1次"], "→ HARD_OPT_PER_EFFECT_SINGLE", 10
    ),
    RegexTemplate(
        "FREQ_CHOOSE_001", "频率-多选一",
        "1回合1次，从以下效果{选择|选}{N}个{发动|适用}",
        ["无'1回合1次'时文本兜底"], "→ CHOOSE_ONE_PER_TURN", 10
    ),
    RegexTemplate(
        "FREQ_SUMMON_001", "频率-召唤限制",
        "「{NAME}」1回合只能有1次特殊召唤",
        ["自己对「{NAME}」1回合只能有1次特殊召唤"], "→ SUMMON_FREQ_HARD_OPT_PER_TURN", 10
    ),
    # ── 触发条件模板 ──
    RegexTemplate(
        "TRIG_BATTLE_DESTROYED_OTHER_001", "触发-非自身战破",
        "{SCOPE}怪兽的战斗让怪兽被破坏时/场合",
        ["{SCOPE}怪兽战斗破坏怪兽时/场合"], "→ ON_BATTLE_DESTROYED_MONSTER_ALL", 20
    ),
    RegexTemplate(
        "TRIG_BATTLE_DESTROYED_ARCH_001", "触发-字段战破",
        "自己的「{ARCHETYPE}」怪兽的战斗让怪兽被破坏时/场合",
        ["自己的「{ARCHETYPE}」怪兽战斗破坏怪兽时/场合"], "→ ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER", 20
    ),
    # ── CHOOSE_ONE模板 ──
    RegexTemplate(
        "CHOOSE_001", "CHOOSE_ONE声明",
        "从以下效果{选择|选}{N}个{发动|适用}",
        [], "→ CHOOSE_ONE关系标记", 15
    ),
    RegexTemplate(
        "CHOOSE_UPGRADE_001", "CHOOSE_ONE升级",
        "{COST_DESC}来发动的场合，可以选{两方|N方}适用",
        [], "→ ConditionalChoiceUpgrade", 30
    ),
    # ── 可选替代费用 ──
    RegexTemplate(
        "OPT_COST_001", "可选替代费用",
        "这张卡也能{把自己...}{解放|送去墓地|除外}来发动",
        ["也能通过...来发动"], "→ OptionalAlternativeActivationCost", 30
    ),
    # ── 自我伤害 ──
    RegexTemplate(
        "SELF_DAMAGE_001", "自我伤害",
        "自己受到{N}伤害",
        ["自己受到{N}点伤害"], "→ SELF_LP_DAMAGE 原子", 30
    ),
    # ── 不能直接攻击 ──
    RegexTemplate(
        "RIDER_DIRECT_001", "不能直接攻击",
        "{这个|此}效果特殊召唤的怪兽不能直接攻击",
        [], "→ RIDER_CANNOT_DIRECT_ATTACK", 30
    ),
    RegexTemplate(
        "RIDER_ATTACK_001", "不能攻击",
        "{这个|此}效果特殊召唤的怪兽不能攻击",
        [], "→ RIDER_CANNOT_ATTACK", 30
    ),
    # ── ●bullet模板 ──
    RegexTemplate(
        "BULLET_CHOOSE_001", "●bullet CHOOSE_ONE",
        "●{ITEM1}\n●{ITEM2}",
        ["* / · 等变体"], "→ 子Effect解析", 5
    ),
    RegexTemplate(
        "BULLET_COND_001", "●bullet 条件分支",
        "●{N}张以上：{EFFECT}",
        [], "→ ConditionalAtomGroup", 10
    ),
    # ── 旧卡cost/effect边界模板 ──
    RegexTemplate(
        "LEGACY_COST_001", "旧卡cost句号分隔",
        "{COST_ACTION}。{EFFECT_RESULT}。{FREQ_DECL}",
        ["{COST_ACTION}，{EFFECT_RESULT}"], "→ cost/effect分割", 40
    ),
    RegexTemplate(
        "LEGACY_COST_VERB_001", "旧卡cost动词识别",
        "把自己场上存在的{NUM}张{SCOPE}送去墓地",
        ["把自己{SCOPE}解放", "丢弃{NUM}张手卡", "把自己{SCOPE}除外"],
        "→ cost_type从CostVerbPattern表映射", 40
    ),
    RegexTemplate(
        "LEGACY_FREQ_END_001", "旧卡句号+频率",
        "这个效果1回合可以使用最多{N}次",
        ["这个效果1回合只能使用1次", "这个效果1回合1次"], "→ frequency_restriction提取", 40
    ),
    # ── 自肃模板 ──
    RegexTemplate(
        "SELF_LOCK_POST_ACTIVATION_001", "后置自肃",
        "这个效果的发动后，直到回合结束时不是{ATTR}属性怪兽不能特殊召唤",
        ["这个效果的发动后...不是...怪兽不能特殊召唤"],
        "→ POST_ACTIVATION self_lock", 25
    ),
]


# ===== 正则生成引擎 =====

def generate_regex(template_id: str) -> str:
    r"""从模板ID生成正则表达式（P46-ARCH-1核心函数）
    
    模板中的占位符自动转换为正则捕获组：
    - {NAME} -> [^]]+ or [^]]+
    - {N} -> \d+
    - {select} -> (?:select)
    - {EFFECT_IDS} -> effect IDs
    - {SCOPE} -> .+
    - etc.
    """
    template = None
    for t in TEMPLATES:
        if t.template_id == template_id:
            template = t
            break
    if template is None:
        raise ValueError(f"Unknown template_id: {template_id}")
    
    # 合并模板及其变体
    all_patterns = [template.template] + template.known_variants
    
    regex_parts = []
    for pattern in all_patterns:
        p = re.escape(pattern)
        # 反向转义占位符
        # {NAME} → 卡片名占位
        p = p.replace(r'\{NAME\}', r'[^」]+')
        # {N} / {NUM} → 数字
        p = p.replace(r'\{N\}', r'\d+')
        p = p.replace(r'\{NUM\}', r'\d+')
        # 选择项
        p = p.replace(r'\{选择\|选\}', r'(?:选择|选)')
        p = p.replace(r'\{发动\|适用\}', r'(?:发动|适用)')
        p = p.replace(r'\{这个\|此\}', r'(?:这个|此)')
        p = p.replace(r'\{解放\|送去墓地\|除外\}', r'(?:解放|送去墓地|除外)')
        p = p.replace(r'\{两方\|N方\}', r'(?:两方|\d+方)')
        # EFFECT_IDS
        p = p.replace(r'\{EFFECT_IDS\}', r'[\u2460-\u2473]+')
        # 通配占位符
        for wildcard in ['{SCOPE}', '{ARCHETYPE}', '{COST_DESC}', '{ATTR}',
                         '{ITEM1}', '{ITEM2}', '{EFFECT}', 
                         '{COST_ACTION}', '{EFFECT_RESULT}', '{FREQ_DECL}',
                         '{把自己\\.\\.\\.}', '{COST}', '{RESULT}']:
            p = p.replace(r'\\' + wildcard.replace('\\', '\\\\'), r'.+')
        
        regex_parts.append(p)
    
    return '|'.join(f'({p})' for p in regex_parts)


def match_template(template_id: str, text: str) -> re.Match | None:
    """使用模板ID匹配文本"""
    regex = generate_regex(template_id)
    return re.search(regex, text)


# ===== 按语义类别查找 =====

def find_templates_by_category(category_prefix: str) -> list[RegexTemplate]:
    """按类别前缀查找模板"""
    return [t for t in TEMPLATES if t.category.startswith(category_prefix)]


def find_template_by_id(template_id: str) -> RegexTemplate | None:
    """精确查找模板"""
    for t in TEMPLATES:
        if t.template_id == template_id:
            return t
    return None
