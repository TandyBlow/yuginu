"""_material_helpers — 由 _material.py 拆出: 融合素材第二段约束提取"""

import re
from model.card import MaterialRequirement

def _extract_fusion_material2(req: MaterialRequirement, after: str):
    """提取融合素材第二段约束（等级/属性/种族等）。
    注意：仅在第一段未设置对应约束时填充，避免覆盖第一段的约束。
    """
    level_m = re.search(r'(\d+)星(以上|以下)?(的)?', after)
    if level_m:
        level_val = int(level_m.group(1))
        if level_m.group(2) == '以上':
            req.level_min = level_val; req.level_max = None
        elif level_m.group(2) == '以下':
            req.level_min = None; req.level_max = level_val
        else:
            req.level_min = level_val; req.level_max = level_val
    attr_m = re.search(r'(暗|光|地|水|炎|风|神)属性', after)
    if attr_m and not req.attribute_restriction:
        req.attribute_restriction = attr_m.group(1)
    race_m = re.search(r'([一-鿿]+)族', after)
    if race_m:
        if not req.race_restriction:
            req.race_restriction = race_m.group(1)
        else:
            req.extra_constraints.append(f'种族={race_m.group(1)}族')
    count_m = re.search(r'[×x](\d+)', after)
    if count_m:
        req.min_count = int(count_m.group(1))
    arch_m = re.search(r'「([^」]+)」', after)
    if arch_m and not req.archetype_restriction:
        req.archetype_restriction = arch_m.group(1)
