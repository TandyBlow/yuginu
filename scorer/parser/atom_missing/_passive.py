"""_passive — 由 atom_missing.py 拆出"""


def _detect_passive_implicit_summon_condition(effect_text: str):
    """「这个方法特殊召唤的这张卡的攻击力·守备力变成10000」
    自动检测为PASSIVE + SPECIAL_SUMMONED_BY_OWN_RULE
    """
    import re
    m = re.search(r'这个方法特殊召唤的这张卡的(攻击力|守备力|攻击力·守备力)变[成位](\d+)', effect_text)
    if m and not re.search(r'(?:发动|才能|场合|时)', effect_text):
        return True
    return False
