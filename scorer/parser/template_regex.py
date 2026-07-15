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

class RegexGenerator:
    """
    从模板表生成正则。
    使用方法：
        gen = RegexGenerator()
        gen.add_template(template)
        pattern = gen.generate("FREQ_LAUNCH_001", NAME="青眼白龙")
        match = pattern.search(text)
    """

    def __init__(self):
        self.templates: dict[str, RegexTemplate] = {}
        self._init_default_templates()

    def _init_default_templates(self):
        """加载框架§2.0中定义的所有模板"""
        for t in TEMPLATES:
            self.templates[t.template_id] = t

    def add_template(self, template: RegexTemplate):
        """添加一个模板"""
        self.templates[template.template_id] = template

    def generate(self, template_id: str, **kwargs) -> re.Pattern:
        r"""从模板ID生成编译后的正则表达式

        kwargs中的占位符值会被直接替换到生成的正则中（如 NAME="青眼白龙"）。
        未提供的占位符自动转换为通用捕获组。
        """
        template = self.templates.get(template_id)
        if template is None:
            raise ValueError(f"Unknown template_id: {template_id}")

        # 合并模板及其变体
        all_patterns = [template.template] + template.known_variants

        regex_parts = []
        for pattern in all_patterns:
            p = pattern
            # 如果传入了kwargs，替换实际值（如 NAME="青眼白龙" 替换 {NAME} 为具体卡名）
            for key, value in kwargs.items():
                p = p.replace('{' + key + '}', re.escape(value))
            # 默认占位符替换为通配模式
            p = p.replace('{NAME}', r'[^」]+')
            p = p.replace('{N}', r'\d+')
            p = p.replace('{NUM}', r'\d+')
            p = p.replace('{选择|选}', r'(?:选择|选)')
            p = p.replace('{发动|适用}', r'(?:发动|适用)')
            p = p.replace('{这个|此}', r'(?:这个|此)')
            p = p.replace('{解放|送去墓地|除外}', r'(?:解放|送去墓地|除外)')
            p = p.replace('{两方|N方}', r'(?:两方|\d+方)')
            p = p.replace('{EFFECT_IDS}', r'[\u2460-\u2473]+')
            for wildcard in ['{SCOPE}', '{ARCHETYPE}', '{COST_DESC}', '{ATTR}',
                             '{ITEM1}', '{ITEM2}', '{EFFECT}',
                             '{COST_ACTION}', '{EFFECT_RESULT}', '{FREQ_DECL}',
                             '{把自己...}', '{COST}', '{RESULT}']:
                p = p.replace(wildcard, r'.+')
            regex_parts.append(p)

        return re.compile('|'.join(regex_parts), re.DOTALL)

    def match_template(self, text: str, template_id: str) -> re.Match | None:
        """尝试用指定模板匹配文本"""
        pattern = self.generate(template_id)
        return pattern.search(text)

    def match_category(self, text: str, category: str) -> tuple[str, re.Match] | None:
        """在指定类别中搜索第一个匹配的模板"""
        for tid, tmpl in self.templates.items():
            if tmpl.category == category:
                match = self.match_template(text, tid)
                if match:
                    return (tid, match)
        return None

    def add_known_variant(self, template_id: str, variant_regex: str):
        """添加已知变体（框架迭代中发现的文本变体）"""
        if template_id in self.templates:
            self.templates[template_id].known_variants.append(variant_regex)


# ===== 模块级便利函数（委托给全局单例） =====

_generator = RegexGenerator()


def generate_regex(template_id: str) -> str:
    r"""从模板ID生成正则表达式字符串（P46-ARCH-1核心函数）

    模板中的占位符自动转换为正则捕获组：
    - {NAME} -> [^]]+ or [^]]+
    - {N} -> \d+
    - {select} -> (?:select)
    - {EFFECT_IDS} -> effect IDs
    - {SCOPE} -> .+
    - etc.
    """
    return _generator.generate(template_id).pattern


def match_template(template_id: str, text: str) -> re.Match | None:
    """使用模板ID匹配文本"""
    return _generator.generate(template_id).search(text)


# ===== 按语义类别查找 =====

def find_templates_by_category(category_prefix: str) -> list[RegexTemplate]:
    """按类别前缀查找模板"""
    return [t for t in TEMPLATES if t.category.startswith(category_prefix)]


def find_template_by_id(template_id: str) -> RegexTemplate | None:
    """精确查找模板"""
    return _generator.templates.get(template_id)
