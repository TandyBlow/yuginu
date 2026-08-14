"""_core — 由 atom_missing.py 拆出"""


from ._group1 import _extract_atoms_group1
from ._group2 import _extract_atoms_group2
from ._group3 import _extract_atoms_group3
from ._group4 import _extract_atoms_group4

def _extract_missing_atoms(atoms: list, text: str, card, original_text: str = ""):
    """
    P50-P57 所有遗漏的原子提取逻辑，精确对应框架指定的正则。
    
    覆盖:
    - NEGATIVE_AURA: 「只要这张卡在怪兽区域存在，其他的自己怪兽不能攻击宣言」
    - PASSIVE_CONDITIONAL_SELF_DESTROY: 「没有场地魔法存在的场合这张卡破坏」
    - SELF_LP_DAMAGE / SELF_BEHAVIOR_RESTRICTION
    - 光环型免疫 (AURA variants)
    - 装备类 (EQUIP_OPPONENT / EQUIP_FROM_FIELD_TO_SELF / EQUIP_TRANSFER)
    - 战斗表示变更 (CHANGE_BATTLE_POSITION)
    - 祭品减免 (NORMAL_SUMMON_COST_REDUCTION)
    - 代替2只解放 (TRIBUTE_SUBSTITUTE_DOUBLE)
    - SET_IN_SLOT / MATERIAL_ROLE_FLEX
    - CONDITIONAL_NORMAL_SUMMON_MODIFICATION
    - PASSIVE_CONDITIONAL_SELF_RESTRICTION
    - ANTI_CHAIN / NEGATE_ACTIVATION_AND_DESTROY 精确区分
    - UNAFFECTED_BY_EFFECTS / UNAFFECTED_BY_SPECIFIC_CARD
    - CANNOT_BE_ATTACK_TARGET
    """
    
    existing = {a.type for a in atoms if a.type}
    scopes = _get_scopes_for_extraction(text, card)
    
    _extract_atoms_group1(atoms, text, card, original_text, existing, scopes)
    
    _extract_atoms_group2(atoms, text, card, original_text, existing, scopes)

    _extract_atoms_group3(atoms, text, card, original_text, existing, scopes)
    
    _extract_atoms_group4(atoms, text, card, original_text, existing, scopes)

    return atoms


def _get_scopes_for_extraction(text: str, card):
    """轻量级scope提取，避免循环导入"""
    import re
    from model.card import ScopeCondition
    scopes = []
    primary = []
    if re.search(r'(?:这张卡|此卡)', text) and '对方' not in text[:20]:
        primary.append(ScopeCondition(scope_type="SELF_ONLY", value=card.cname))
    for m in re.finditer(r'「([^」]+)」', text):
        name = m.group(1)
        if name != card.cname and name not in card.carchetypes:
            primary.append(ScopeCondition(scope_type="EXACT_NAME", value=name))
    if primary:
        scopes.append(primary)
    return scopes


# ===== P53-FIX-2: PASSIVE隐式出场条件 =====
