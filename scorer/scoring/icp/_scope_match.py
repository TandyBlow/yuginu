"""_scope_match — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import List

from model.card import (
    Card, ScopeCondition,
)
from database.card_db import (TYPE_MONSTER, TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION,
                              TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM,
                              TYPE_SPIRIT, TYPE_TUNER, TYPE_GEMINI, TYPE_FLIP, TYPE_TOON, TYPE_UNION)


def _scope_condition_matches_card(X: Card, sc: ScopeCondition) -> bool:
    """检查单张卡X是否匹配单个ScopeCondition（§2.3.2.2 scope_matches）

    支持scope_type:
      ARCHETYPE / ARCHETYPE_MONSTER / ARCHETYPE_CARD, RACE, ATTRIBUTE,
      EXACT_NAME, CARD_TYPE, MONSTER_CARD_TYPE / MONSTER_CARD_TYPE_SINGLE,
      ABILITY, LEVEL (with LTE/GTE/EQ), ATK_RANGE, LOCATION, SELF_ONLY, SELF_EXCLUDED,
      SUMMON_TYPE, BATTLE_POSITION, CONTROL, SPATIAL, ZONE, CHAIN_REFERENCE,
      ANY_MONSTER, ANY_CARD
    """
    st = sc.scope_type
    sv = sc.value
    if st in ("ARCHETYPE", "ARCHETYPE_MONSTER", "ARCHETYPE_CARD"):
        # ARCHETYPE_MONSTER 额外检查必须是怪兽，ARCHETYPE_CARD 无额外限制
        if st == "ARCHETYPE_MONSTER" and not (X.ctype & TYPE_MONSTER):
            return False
        return sv in X.carchetypes
    elif st == "RACE":
        op = getattr(sc, 'operator', 'EQ')
        return (sv in X.crace) != (op == "NEQ")
    elif st == "ATTRIBUTE":
        op = getattr(sc, 'operator', 'EQ')
        return (sv in X.cattr) != (op == "NEQ")
    elif st == "EXACT_NAME":
        return sv == X.cname
    elif st == "CARD_TYPE":
        # spec line 9185-9197: CARD_TYPE中文值匹配
        if sv in ("LINK", "LINKED"):
            return X.clink is not None and X.clink > 0
        ct_name = X.card_type_name
        if sv in ("魔法·陷阱卡", "魔法卡或陷阱卡"):
            return ct_name in ("SPELL", "TRAP")
        elif sv in ("魔法卡",):
            return ct_name == "SPELL"
        elif sv in ("陷阱卡",):
            return ct_name == "TRAP"
        elif sv in ("怪兽卡", "怪兽"):
            return ct_name == "MONSTER"
        if sv in ("MONSTER", "SPELL", "TRAP"):
            return sv == ct_name
        return False
    elif st in ("MONSTER_CARD_TYPE", "MONSTER_CARD_TYPE_SINGLE"):
        # spec line 9195-9208: MONSTER_CARD_TYPE中文→枚举映射
        if not (X.ctype & TYPE_MONSTER):
            return False
        MONSTER_TYPE_CN_TO_BIT = {
            "通常怪兽": TYPE_NORMAL, "效果怪兽": TYPE_EFFECT,
            "融合怪兽": TYPE_FUSION, "同调怪兽": TYPE_SYNCHRO,
            "超量怪兽": TYPE_XYZ, "链接怪兽": TYPE_LINK,
            "连接怪兽": TYPE_LINK, "仪式怪兽": TYPE_RITUAL,
            "灵摆怪兽": TYPE_PENDULUM,
            "NORMAL": TYPE_NORMAL, "EFFECT": TYPE_EFFECT,
            "FUSION": TYPE_FUSION, "SYNCHRO": TYPE_SYNCHRO,
            "XYZ": TYPE_XYZ, "LINK": TYPE_LINK,
            "RITUAL": TYPE_RITUAL, "PENDULUM": TYPE_PENDULUM,
        }
        bit = MONSTER_TYPE_CN_TO_BIT.get(sv, 0)
        return bool(X.ctype & bit)
    elif st == "ABILITY":
        ability_map = {
            'SPIRIT': bool(X.ctype & TYPE_SPIRIT), 'TUNER': bool(X.ctype & TYPE_TUNER),
            'GEMINI': bool(X.ctype & TYPE_GEMINI), 'FLIP': bool(X.ctype & TYPE_FLIP),
            'TOON': bool(X.ctype & TYPE_TOON), 'UNION': bool(X.ctype & TYPE_UNION),
        }
        return ability_map.get(sv, False)
    elif st == "LEVEL":
        # spec line 9172-9179: LEVEL with operators LTE/GTE/EQ
        lv = getattr(X, 'clevel', None) or 0
        try:
            val = int(sv)
        except (ValueError, TypeError):
            return False
        op = getattr(sc, 'operator', 'EQ')
        if op == 'LTE':
            return lv <= val
        elif op == 'GTE':
            return lv >= val
        else:
            return lv == val
    elif st == "LEVEL_EXACT":
        lv = getattr(X, 'clevel', None) or getattr(X, 'crank', None) or 0
        try:
            return lv == int(sv)
        except (ValueError, TypeError):
            return False
    elif st == "ATK_RANGE":
        atk = getattr(X, 'catk', None) or 0
        try:
            min_val = int(getattr(sc, 'min', 0) or 0)
            max_val = int(getattr(sc, 'max', 99999) or 99999)
        except (ValueError, TypeError):
            min_val, max_val = 0, 99999
        return min_val <= atk <= max_val
    elif st == "LOCATION":
        return True  # Location是可达性条件，在calculate_reachability中处理
    elif st == "SELF_ONLY":
        return sv == X.cname
    elif st == "SELF_EXCLUDED":
        return True  # 调用时已排除C自身
    elif st == "SUMMON_TYPE":
        # 此类型用于 trigger_constraint，不在 isd 匹配中使用
        return True  # 默认通过，在TI匹配时由TriggerConstraint处理
    elif st == "BATTLE_POSITION":
        # 表示形式匹配（动态属性，不在静态card匹配中使用）
        return True  # 默认通过
    elif st == "CONTROL":
        # 控制者匹配："自己场上" / "对方场上"
        # 静态匹配中无法判断 → 默认通过（由 TO/TI 动态检查）
        return True
    elif st == "SPATIAL":
        # 空间关系匹配：在静态 card 匹配中无法评估——SPATIAL 依赖场上布置
        # 默认返回 True（在动态 TI/TO 匹配中由实际场面状态判定）
        return True
    elif st == "ZONE":
        # 区域约束匹配：静态 card 匹配中无法判定区域占用
        # 默认返回 True（在动态 ISD/出场路径判定中处理）
        return True
    elif st == "CHAIN_REFERENCE":
        # 链式参照（"那张卡"）：仅指代触发事件的源卡
        # 静态匹配无法判定，默认返回 True
        return True
    elif st == "ANY_MONSTER":
        return X.ctype & TYPE_MONSTER
    elif st == "ANY_CARD":
        return True
    return False


# §4.2 match_single_scope 公共接口（委托给 _scope_condition_matches_card）


def match_single_scope(scope_cond: ScopeCondition, card: Card) -> bool:
    """检查卡片card是否匹配单个scope条件。

    在 §4.2 的 match_single_scope 中，ABILITY 匹配规则：
    检查卡片的对应能力属性（如 bool(card.ctype & TYPE_TUNER) 对应 TUNER，
    bool(card.ctype & TYPE_GEMINI) 对应 GEMINI 等）。
    """
    return _scope_condition_matches_card(card, scope_cond)


def matches(card_in_deck: Card, scopes_groups: List[List[ScopeCondition]]) -> bool:
    """
    检查card_in_deck是否匹配scopes_groups中的任一ScopeGroup（OR语义）。

    ScopeGroup之间为OR关系，任一ScopeGroup全部满足 → 整体满足。
    空scopes_groups = 无限制 → 返回True。

    spec line 9141-9147: matches函数
    """
    if not scopes_groups:
        return True
    for group in scopes_groups:
        if matches_group(card_in_deck, group):
            return True
    return False


def matches_group(card_in_deck: Card, group: List[ScopeCondition]) -> bool:
    """
    检查card_in_deck是否满足group内所有scope条件（AND语义）。

    spec line 9149-9155: matches_group函数
    """
    if not group:
        return True
    for scope in group:
        if not match_single_scope(scope, card_in_deck):
            return False
    return True
