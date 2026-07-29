"""generator — 由 template_regex.py 拆出"""

import re
from dataclasses import dataclass, field

from .templates import TEMPLATES, RegexTemplate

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
