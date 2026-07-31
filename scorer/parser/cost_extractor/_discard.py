"""_discard — 丢弃cost限定子类型判定（由 _core.py 拆出，P58）"""

import re


def _discard_cost_subtype(clause: str) -> str:
    """§3.2.2 丢弃cost限定子类型（L5885-5890），保守判定：不确定→COST_DISCARD"""
    # ① 字段/系列限定：名字带有「X」/「X」字段/系列/卡/怪兽 → 特定字段手卡
    if re.search(r'名字带有「[^」]+」|「[^」]+」[^，。\n]{0,8}(?:字段|系列|卡|怪兽)', clause):
        return "COST_DISCARD_WITH_ARCHETYPE"
    # ② 指定卡名：「」引号内完整卡名（未被泛化词限定）→ 特定手卡
    if re.search(r'「[^」]+」', clause) and not re.search(r'「[^」]+」[^，。\n]{0,8}(?:卡|怪兽|魔法|陷阱)', clause):
        return "COST_DISCARD_SPECIFIC"
    # ③ 属性限定：光/暗/水/火/风/地/炎/神 + 属性
    if re.search(r'(?:光|暗|水|火|风|地|炎|神)属性', clause):
        return "COST_DISCARD_WITH_ATTRIBUTE"
    # ④ 种族限定：X族
    if re.search(r'[^，。\n]{1,4}族', clause):
        return "COST_DISCARD_WITH_RACE"
    # ⑤ 卡片类型限定：怪兽/魔法/陷阱
    if re.search(r'(?:怪兽|魔法|陷阱)', clause):
        return "COST_DISCARD_WITH_TYPE"
    return "COST_DISCARD"
