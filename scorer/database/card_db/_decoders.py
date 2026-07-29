"""_decoders — 由 card_db.py 拆出"""


from ._constants import TYPE_CONTINUOUS, TYPE_COUNTER, TYPE_EFFECT, TYPE_EQUIP, TYPE_FIELD, TYPE_FUSION, TYPE_LINK, TYPE_MONSTER, TYPE_NORMAL, TYPE_PENDULUM, TYPE_QUICKPLAY, TYPE_RITUAL, TYPE_SPELL, TYPE_SYNCHRO, TYPE_TRAP, TYPE_XYZ

def is_monster(type_val: int) -> bool:
    """判定是否为怪兽卡"""
    return bool(type_val & TYPE_MONSTER)


def determine_card_type(type_val: int) -> str:
    """判定卡片大类"""
    if type_val & TYPE_MONSTER:
        return "MONSTER"
    elif type_val & TYPE_SPELL:
        return "SPELL"
    elif type_val & TYPE_TRAP:
        return "TRAP"
    raise ValueError(f"Unknown card type: {type_val:#x}")


def determine_monster_type(type_val: int) -> str | None:
    """判定怪兽子类型（仅当 is_monster=True 时调用）"""
    if not (type_val & TYPE_MONSTER):
        return None
    if type_val & TYPE_LINK:
        return "LINK"
    if type_val & TYPE_XYZ:
        return "XYZ"
    if type_val & TYPE_SYNCHRO:
        return "SYNCHRO"
    if type_val & TYPE_FUSION:
        return "FUSION"
    if type_val & TYPE_RITUAL:
        return "RITUAL"
    if type_val & TYPE_PENDULUM:
        if type_val & TYPE_NORMAL:
            return "NORMAL"
        return "PENDULUM"
    if type_val & TYPE_EFFECT:
        return "EFFECT"
    if type_val & TYPE_NORMAL:
        return "NORMAL"
    return "EFFECT"  # fallback


def determine_spell_type(type_val: int) -> str:
    """判定魔法卡子类型"""
    if type_val & TYPE_QUICKPLAY:
        return "QUICKPLAY"
    if type_val & TYPE_RITUAL:
        return "RITUAL"
    if type_val & TYPE_CONTINUOUS:
        return "CONTINUOUS"
    if type_val & TYPE_EQUIP:
        return "EQUIP"
    if type_val & TYPE_FIELD:
        return "FIELD"
    return "NORMAL"


def determine_trap_type(type_val: int) -> str:
    """判定陷阱卡子类型"""
    if type_val & TYPE_COUNTER:
        return "COUNTER"
    if type_val & TYPE_CONTINUOUS:
        return "CONTINUOUS"
    return "NORMAL"


def normalize_atk(raw_atk: int) -> int | None:
    if raw_atk < 0:
        return None  # "?"
    return raw_atk


def normalize_def(raw_def: int, monster_type: str | None) -> int | None:
    if monster_type == "LINK":
        # def 字段是 link_arrows 位掩码，不是守备力
        return None
    if raw_def < 0:
        return None  # "?"
    return raw_def


def decode_level(raw_level: int) -> dict:
    """解码 level 字段（复合编码）"""
    return {
        "level_or_rank": raw_level & 0xFF,      # 低8位：等级或阶级
        "pendulum_scale_left": (raw_level >> 24) & 0xFF,   # 灵摆左刻度
        "pendulum_scale_right": (raw_level >> 16) & 0xFF,  # 灵摆右刻度
    }


def decode_link_arrows(raw_def: int) -> list[str]:
    """从 def 字段解码链接箭头方向"""
    arrows = []
    directions = {
        0x1: "BOTTOM_LEFT",
        0x2: "BOTTOM",
        0x4: "BOTTOM_RIGHT",
        0x8: "LEFT",
        0x20: "RIGHT",
        0x40: "TOP_LEFT",
        0x80: "TOP",
        0x100: "TOP_RIGHT",
    }
    for mask, name in directions.items():
        if raw_def & mask:
            arrows.append(name)
    return arrows


# 属性位掩码
