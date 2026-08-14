"""_constants — 由 card_db.py 拆出"""


TYPE_MONSTER      = 0x1


TYPE_SPELL        = 0x2


TYPE_TRAP         = 0x4


TYPE_NORMAL       = 0x10


TYPE_EFFECT       = 0x20


TYPE_FUSION       = 0x40


TYPE_RITUAL       = 0x80


TYPE_TRAP_MONSTER = 0x100


TYPE_SPIRIT       = 0x200


TYPE_UNION        = 0x400


TYPE_GEMINI       = 0x800


TYPE_TUNER        = 0x1000


TYPE_SYNCHRO      = 0x2000


TYPE_TOKEN        = 0x4000


TYPE_QUICKPLAY    = 0x10000


TYPE_CONTINUOUS   = 0x20000


TYPE_EQUIP        = 0x40000


TYPE_FIELD        = 0x80000


TYPE_COUNTER      = 0x100000


TYPE_FLIP         = 0x200000


TYPE_TOON         = 0x400000


TYPE_XYZ          = 0x800000


TYPE_PENDULUM     = 0x1000000


TYPE_LINK         = 0x4000000


# —————— 类型判定函数 ——————


ATTR_EARTH  = 0x01


ATTR_WATER  = 0x02


ATTR_FIRE   = 0x04


ATTR_WIND   = 0x08


ATTR_LIGHT  = 0x10


ATTR_DARK   = 0x20


ATTR_DIVINE = 0x40


ATTRIBUTE_MAP = {
    ATTR_EARTH: "地", ATTR_WATER: "水", ATTR_FIRE: "炎",
    ATTR_WIND: "风", ATTR_LIGHT: "光", ATTR_DARK: "暗", ATTR_DIVINE: "神",
}

# 种族映射


RACE_MAP = {
    0x1: "战士族", 0x2: "魔法师族", 0x4: "天使族", 0x8: "恶魔族",
    0x10: "不死族", 0x20: "机械族", 0x40: "水族", 0x80: "炎族",
    0x100: "岩石族", 0x200: "鸟兽族", 0x400: "植物族", 0x800: "昆虫族",
    0x1000: "雷族", 0x2000: "龙族", 0x4000: "兽族", 0x8000: "兽战士族",
    0x10000: "恐龙族", 0x20000: "鱼族", 0x40000: "海龙族",
    0x80000: "爬虫类族", 0x100000: "念动力族", 0x200000: "幻神兽族",
    0x400000: "创造神族", 0x800000: "幻龙族", 0x1000000: "电子界族",
    0x2000000: "幻想魔族",
}

# 链接箭头掩码 → 显示字形


LINK_ARROW_MAP = {
    0x1: "↙", 0x2: "↓", 0x4: "↘",
    0x8: "←", 0x20: "→",
    0x40: "↖", 0x80: "↑", 0x100: "↗",
}
