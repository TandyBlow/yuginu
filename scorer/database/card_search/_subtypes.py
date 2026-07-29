"""_subtypes — 由 card_search.py 拆出"""


from ._constants import (TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM, TYPE_TUNER, TYPE_FLIP, TYPE_TOON, TYPE_SPIRIT, TYPE_UNION, TYPE_GEMINI, TYPE_TOKEN, TYPE_SPELL, TYPE_TRAP, TYPE_QUICKPLAY, TYPE_CONTINUOUS, TYPE_EQUIP, TYPE_FIELD, TYPE_COUNTER)

def _get_monster_subtype_bitmask(subtype: str) -> int:
    """将怪兽子类型字符串转为位掩码"""
    mapping = {
        "normal": TYPE_NORMAL,
        "通常": TYPE_NORMAL,
        "effect": TYPE_EFFECT,
        "效果": TYPE_EFFECT,
        "fusion": TYPE_FUSION,
        "融合": TYPE_FUSION,
        "synchro": TYPE_SYNCHRO,
        "同调": TYPE_SYNCHRO,
        "xyz": TYPE_XYZ,
        "超量": TYPE_XYZ,
        "link": TYPE_LINK,
        "链接": TYPE_LINK,
        "ritual": TYPE_RITUAL,
        "仪式": TYPE_RITUAL,
        "pendulum": TYPE_PENDULUM,
        "灵摆": TYPE_PENDULUM,
        "tuner": TYPE_TUNER,
        "调整": TYPE_TUNER,
        "flip": TYPE_FLIP,
        "翻转": TYPE_FLIP,
        "toon": TYPE_TOON,
        "卡通": TYPE_TOON,
        "spirit": TYPE_SPIRIT,
        "灵魂": TYPE_SPIRIT,
        "union": TYPE_UNION,
        "同盟": TYPE_UNION,
        "gemini": TYPE_GEMINI,
        "二重": TYPE_GEMINI,
        "token": TYPE_TOKEN,
        "衍生物": TYPE_TOKEN,
    }
    return mapping.get(subtype, 0)


def _get_spell_subtype_bitmask(subtype: str) -> int:
    mapping = {
        "normal": TYPE_SPELL,  # 通常魔法 = 仅 SPELL 位
        "通常": TYPE_SPELL,
        "quickplay": TYPE_QUICKPLAY,
        "速攻": TYPE_QUICKPLAY,
        "continuous": TYPE_CONTINUOUS,
        "永续": TYPE_CONTINUOUS,
        "equip": TYPE_EQUIP,
        "装备": TYPE_EQUIP,
        "field": TYPE_FIELD,
        "场地": TYPE_FIELD,
        "ritual": TYPE_RITUAL,
        "仪式": TYPE_RITUAL,
    }
    return mapping.get(subtype, 0)


def _get_trap_subtype_bitmask(subtype: str) -> int:
    mapping = {
        "normal": TYPE_TRAP,  # 通常陷阱 = 仅 TRAP 位
        "通常": TYPE_TRAP,
        "continuous": TYPE_CONTINUOUS,
        "永续": TYPE_CONTINUOUS,
        "counter": TYPE_COUNTER,
        "反击": TYPE_COUNTER,
    }
    return mapping.get(subtype, 0)
