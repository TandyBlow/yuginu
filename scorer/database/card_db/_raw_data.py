"""_raw_data — 由 card_db.py 拆出"""


from dataclasses import dataclass

@dataclass
class RawCardData:
    id: int
    ot: int
    alias: int
    setcode: int
    card_type: int
    atk_raw: int
    def_raw: int
    level_raw: int
    race: int
    attribute: int
    category: int
    name: str = ""
    desc: str = ""
    pendulum_effect: str = ""


# 常见英中字段名映射（英文名 → 中文 setname）
