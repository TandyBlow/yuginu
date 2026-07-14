"""
database/card_search.py — 多维度卡片搜索引擎

支持从任意角度搜索卡片：
  - 卡名（模糊/精确）
  - 卡片类型（怪兽/魔法/陷阱）及子类型
  - 属性、种族
  - 星级/阶级/LINK值/灵摆刻度
  - ATK/DEF 范围
  - 字段/系列（archetype）
  - 效果文本关键词
  - 素材要求
  - 罕贵度（N/R/SR/UR）
  - 禁限状态
  - 所属卡包
  - 各种特性标记（调整/翻转/灵魂/卡通/同盟/二重等）

用法示例:
    from database.card_search import CardSearchCriteria, search_cards

    db = CardDatabase("cards.cdb", "strings.conf")

    # 搜索炎属性·龙族·4星怪兽
    results = db.search(CardSearchCriteria(
        card_type="monster", attribute="炎", race="龙族", level=4
    ))

    # 搜索效果文本含"破坏"且含"抽卡"的怪兽
    results = db.search(CardSearchCriteria(
        card_type="monster",
        effect_keywords=["破坏", "抽卡"],
        effect_keyword_mode="AND"
    ))

    # 搜索UR罕贵且属"Master Pack"的卡
    results = db.search(CardSearchCriteria(
        rarity="UR", pack_name="Master Pack"
    ))

    # 搜索"青眼"字段的卡
    results = db.search(CardSearchCriteria(archetype="青眼"))
"""

from __future__ import annotations

import sqlite3
import re
from dataclasses import dataclass, field
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from model.card import Card


# ─── 位掩码常量（与 card_db.py 保持一致） ───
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

# 属性
ATTR_EARTH  = 0x01
ATTR_WATER  = 0x02
ATTR_FIRE   = 0x04
ATTR_WIND   = 0x08
ATTR_LIGHT  = 0x10
ATTR_DARK   = 0x20
ATTR_DIVINE = 0x40

ATTRIBUTE_MAP = {
    "地": ATTR_EARTH, "水": ATTR_WATER, "炎": ATTR_FIRE,
    "风": ATTR_WIND, "光": ATTR_LIGHT, "暗": ATTR_DARK, "神": ATTR_DIVINE,
}
ATTRIBUTE_REVERSE = {v: k for k, v in ATTRIBUTE_MAP.items()}

# 种族
RACE_MAP = {
    "战士族": 0x1, "魔法师族": 0x2, "天使族": 0x4, "恶魔族": 0x8,
    "不死族": 0x10, "机械族": 0x20, "水族": 0x40, "炎族": 0x80,
    "岩石族": 0x100, "鸟兽族": 0x200, "植物族": 0x400, "昆虫族": 0x800,
    "雷族": 0x1000, "龙族": 0x2000, "兽族": 0x4000, "兽战士族": 0x8000,
    "恐龙族": 0x10000, "鱼族": 0x20000, "海龙族": 0x40000,
    "爬虫类族": 0x80000, "念动力族": 0x100000, "幻神兽族": 0x200000,
    "创造神族": 0x400000, "幻龙族": 0x800000, "电子界族": 0x1000000,
    "幻想魔族": 0x2000000,
}
RACE_REVERSE = {v: k for k, v in RACE_MAP.items()}

# 禁限状态
BANLIST_STATUS_MAP = {
    "无限制": "Unlimited",
    "限制": "Limited",
    "准限制": "Semi-Limited",
    "禁止": "Forbidden",
}

# 罕贵度
RARITY_LIST = ["N", "R", "SR", "UR"]


@dataclass
class CardSearchCriteria:
    """多维度卡片搜索条件

    所有字段均为可选，None 表示不筛选该维度。
    多个非 None 条件之间为 AND 关系。
    """

    # ── 卡名 ──
    name: Optional[str] = None           # 卡名（LIKE 模糊匹配）
    name_exact: Optional[str] = None     # 卡名（精确匹配）

    # ── 卡片类型 ──
    card_type: Optional[str] = None      # "monster" / "spell" / "trap"
    # 怪兽子类型（可多选，OR 关系）
    monster_types: Optional[list[str]] = None
    # 魔法子类型
    spell_types: Optional[list[str]] = None
    # 陷井子类型
    trap_types: Optional[list[str]] = None

    # ── 基础属性 ──
    attribute: Optional[str] = None      # 地/水/炎/风/光/暗/神
    race: Optional[str] = None           # 种族名（如"龙族"）
    race_keyword: Optional[str] = None   # 种族关键词模糊匹配（如"龙"匹配龙族、海龙族、幻龙族）

    # ── 等级/阶级/LINK/灵摆刻度 ──
    level: Optional[int] = None          # 精确等级
    level_min: Optional[int] = None      # 等级下限
    level_max: Optional[int] = None      # 等级上限
    rank: Optional[int] = None           # 精确阶级
    rank_min: Optional[int] = None
    rank_max: Optional[int] = None
    link_rating: Optional[int] = None    # 精确 LINK 值
    link_rating_min: Optional[int] = None
    link_rating_max: Optional[int] = None
    pendulum_scale: Optional[int] = None # 精确灵摆刻度
    pendulum_scale_min: Optional[int] = None
    pendulum_scale_max: Optional[int] = None

    # ── ATK/DEF ──
    atk: Optional[int] = None            # 精确攻击力
    atk_min: Optional[int] = None
    atk_max: Optional[int] = None
    def_: Optional[int] = None           # 精确守备力
    def_min: Optional[int] = None
    def_max: Optional[int] = None

    # ── 字段/系列 ──
    archetype: Optional[str] = None      # 字段名（精确匹配，如"青眼"）

    # ── 效果文本 ──
    effect_keywords: Optional[list[str]] = None  # 效果文本关键词列表
    effect_keyword_mode: str = "AND"             # "AND" 全部匹配 / "OR" 任一匹配
    effect_regex: Optional[str] = None           # 效果文本正则表达式

    # ── 素材要求（在效果文本中搜索素材相关关键词） ──
    material_keywords: Optional[list[str]] = None  # 如 ["调整", "调整以外"]
    material_keyword_mode: str = "AND"

    # ── 特有标记 ──
    is_tuner: Optional[bool] = None      # 调整
    is_flip: Optional[bool] = None       # 翻转
    is_toon: Optional[bool] = None       # 卡通
    is_spirit: Optional[bool] = None     # 灵魂
    is_union: Optional[bool] = None      # 同盟
    is_gemini: Optional[bool] = None     # 二重
    is_pendulum: Optional[bool] = None   # 灵摆
    has_effect: Optional[bool] = None    # 有效果（非通常怪兽）

    # ── 罕贵度 ──
    rarity: Optional[str] = None         # N / R / SR / UR
    rarities: Optional[list[str]] = None # 多个罕贵度（OR）

    # ── 禁限状态 ──
    banlist_status: Optional[str] = None       # 无限制/限制/准限制/禁止
    banlist_statuses: Optional[list[str]] = None  # 多个状态（OR）

    # ── 卡包 ──
    pack_name: Optional[str] = None      # 卡包名（LIKE 模糊匹配）
    pack_type: Optional[str] = None      # 卡包类型: master/secret/structure/legacy/selection/solo

    # ── 其他 ──
    category: Optional[int] = None       # 官方分类位掩码（用于"包含XX效果"）
    setcode: Optional[int] = None        # 字段编码（16位精度）
    setcodes: Optional[list[int]] = None  # 多个字段编码（OR关系，匹配任意一个）
    cannot_be_special_summoned: Optional[bool] = None
    cannot_be_normal_summoned: Optional[bool] = None

    # ── 翻页 ──
    limit: int = 100                     # 最多返回数量
    offset: int = 0                      # 偏移量

    # ── 排序 ──
    order_by: Optional[str] = None       # "name" / "atk" / "level" / "rarity" / "release_date"
    order_desc: bool = False


def _add_setcode_filter(wheres: list[str], params: list, setcode_list: list[int]):
    """为多个 setcode 值生成 SQL OR 过滤条件。

    每个 setcode 值需要在 d.setcode 的4个16位slot中任意一个匹配。
    """
    all_parts = []
    for sc in setcode_list:
        sc_16 = sc & 0xFFFF
        if sc_16 == 0:
            continue
        for slot in range(4):
            shift = 16 * slot
            all_parts.append("((d.setcode >> ?) & 0xFFFF) = ?")
            params.extend([shift, sc_16])
    if all_parts:
        wheres.append("(" + " OR ".join(all_parts) + ")")


def search_cards(conn: sqlite3.Connection, criteria: CardSearchCriteria) -> list[int]:
    """使用 SQL 高效筛选卡片 ID 列表。

    Args:
        conn: SQLite 连接
        criteria: 搜索条件

    Returns:
        匹配的 card_id 列表（已去重，按条件排序）
    """
    wheres: list[str] = []
    params: list = []
    from_clause = "FROM datas d LEFT JOIN texts t ON d.id=t.id"
    joins: list[str] = []
    select_cols: list[str] = ["DISTINCT d.id"]

    # ── 卡名 ──
    if criteria.name:
        wheres.append("t.name LIKE ?")
        params.append(f"%{criteria.name}%")
    if criteria.name_exact:
        wheres.append("t.name = ?")
        params.append(criteria.name_exact)

    # ── 卡片类型 ──
    if criteria.card_type:
        ct = criteria.card_type.lower()
        if ct == "monster":
            wheres.append("(d.type & ?) != 0")
            params.append(TYPE_MONSTER)
        elif ct in ("spell", "魔法"):
            wheres.append("(d.type & ?) != 0")
            params.append(TYPE_SPELL)
        elif ct in ("trap", "陷阱"):
            wheres.append("(d.type & ?) != 0")
            params.append(TYPE_TRAP)

    # ── 怪兽子类型 ──
    if criteria.monster_types:
        mt_wheres = []
        for mt in criteria.monster_types:
            mt_lower = mt.lower().strip()
            mask = _get_monster_subtype_bitmask(mt_lower)
            if mask:
                mt_wheres.append("(d.type & ?) != 0")
                params.append(mask)
        if mt_wheres:
            wheres.append("(" + " OR ".join(mt_wheres) + ")")

    # ── 魔法子类型 ──
    if criteria.spell_types:
        st_wheres = []
        for st in criteria.spell_types:
            mask = _get_spell_subtype_bitmask(st.lower().strip())
            if mask:
                st_wheres.append("(d.type & ?) != 0")
                params.append(mask)
        if st_wheres:
            wheres.append("((" + " OR ".join(st_wheres) + ") AND (d.type & ?) != 0)")
            params.append(TYPE_SPELL)

    # ── 陷阱子类型 ──
    if criteria.trap_types:
        tt_wheres = []
        for tt in criteria.trap_types:
            mask = _get_trap_subtype_bitmask(tt.lower().strip())
            if mask:
                tt_wheres.append("(d.type & ?) != 0")
                params.append(mask)
        if tt_wheres:
            wheres.append("((" + " OR ".join(tt_wheres) + ") AND (d.type & ?) != 0)")
            params.append(TYPE_TRAP)

    # ── 属性 ──
    if criteria.attribute:
        attr_mask = ATTRIBUTE_MAP.get(criteria.attribute)
        if attr_mask:
            wheres.append("(d.attribute & ?) != 0")
            params.append(attr_mask)

    # ── 种族 ──
    if criteria.race:
        race_code = RACE_MAP.get(criteria.race)
        if race_code:
            wheres.append("d.race = ?")
            params.append(race_code)

    # ── 种族关键词模糊 ──
    if criteria.race_keyword:
        matching_races = [code for name, code in RACE_MAP.items()
                          if criteria.race_keyword in name]
        if matching_races:
            placeholders = ",".join(["?"] * len(matching_races))
            wheres.append(f"d.race IN ({placeholders})")
            params.extend(matching_races)
        else:
            # 没有匹配的种族，返回空
            wheres.append("1=0")

    # ── 等级/阶级/LINK/灵摆刻度 ──
    if criteria.level is not None:
        lv = criteria.level
        wheres.append(
            "(d.level & 0xFF) = ? AND (d.type & ?) = 0 AND (d.type & ?) = 0 AND (d.type & ?) = 0"
        )
        params.extend([lv, TYPE_XYZ, TYPE_LINK, TYPE_PENDULUM])
    if criteria.level_min is not None:
        wheres.append(
            "(d.level & 0xFF) >= ? AND (d.type & ?) = 0 AND (d.type & ?) = 0"
        )
        params.extend([criteria.level_min, TYPE_XYZ, TYPE_LINK])
    if criteria.level_max is not None:
        wheres.append(
            "(d.level & 0xFF) <= ? AND (d.type & ?) = 0 AND (d.type & ?) = 0"
        )
        params.extend([criteria.level_max, TYPE_XYZ, TYPE_LINK])

    if criteria.rank is not None:
        wheres.append("(d.level & 0xFF) = ? AND (d.type & ?) != 0")
        params.extend([criteria.rank, TYPE_XYZ])
    if criteria.rank_min is not None:
        wheres.append("(d.level & 0xFF) >= ? AND (d.type & ?) != 0")
        params.extend([criteria.rank_min, TYPE_XYZ])
    if criteria.rank_max is not None:
        wheres.append("(d.level & 0xFF) <= ? AND (d.type & ?) != 0")
        params.extend([criteria.rank_max, TYPE_XYZ])

    if criteria.link_rating is not None:
        wheres.append("(d.level & 0xFF) = ? AND (d.type & ?) != 0")
        params.extend([criteria.link_rating, TYPE_LINK])
    if criteria.link_rating_min is not None:
        wheres.append("(d.level & 0xFF) >= ? AND (d.type & ?) != 0")
        params.extend([criteria.link_rating_min, TYPE_LINK])
    if criteria.link_rating_max is not None:
        wheres.append("(d.level & 0xFF) <= ? AND (d.type & ?) != 0")
        params.extend([criteria.link_rating_max, TYPE_LINK])

    if criteria.pendulum_scale is not None:
        ps = criteria.pendulum_scale
        wheres.append(
            "((d.level >> 24) & 0xFF) = ? OR ((d.level >> 16) & 0xFF) = ?"
        )
        params.extend([ps, ps])
    if criteria.pendulum_scale_min is not None:
        wheres.append(
            "((d.level >> 24) & 0xFF) >= ? OR ((d.level >> 16) & 0xFF) >= ?"
        )
        params.append(criteria.pendulum_scale_min)
    if criteria.pendulum_scale_max is not None:
        wheres.append(
            "((d.level >> 24) & 0xFF) <= ? OR ((d.level >> 16) & 0xFF) <= ?"
        )
        params.append(criteria.pendulum_scale_max)

    # ── ATK/DEF ──
    if criteria.atk is not None:
        wheres.append("d.atk = ?")
        params.append(criteria.atk)
    if criteria.atk_min is not None:
        wheres.append("d.atk >= ?")
        params.append(criteria.atk_min)
    if criteria.atk_max is not None:
        wheres.append("d.atk <= ?")
        params.append(criteria.atk_max)

    if criteria.def_ is not None:
        wheres.append("d.def = ?")
        params.append(criteria.def_)
    if criteria.def_min is not None:
        wheres.append("d.def >= ?")
        params.append(criteria.def_min)
    if criteria.def_max is not None:
        wheres.append("d.def <= ?")
        params.append(criteria.def_max)

    # ── 效果文本关键词 ──
    if criteria.effect_keywords:
        if criteria.effect_keyword_mode.upper() == "AND":
            for kw in criteria.effect_keywords:
                wheres.append("(t.desc LIKE ? OR t.str1 LIKE ?)")
                params.extend([f"%{kw}%", f"%{kw}%"])
        else:  # OR
            or_parts = []
            for kw in criteria.effect_keywords:
                or_parts.append("(t.desc LIKE ? OR t.str1 LIKE ?)")
                params.extend([f"%{kw}%", f"%{kw}%"])
            wheres.append("(" + " OR ".join(or_parts) + ")")

    # ── 效果文本正则 ──
    if criteria.effect_regex:
        # SQLite 的 REGEXP 需要自定义函数，这里先用 LIKE 做一个宽泛预筛
        # 实际正则匹配在 Python 层完成
        pass

    # ── 素材关键词 ──
    if criteria.material_keywords:
        if criteria.material_keyword_mode.upper() == "AND":
            for kw in criteria.material_keywords:
                wheres.append("(t.desc LIKE ?)")
                params.append(f"%{kw}%")
        else:
            or_parts = []
            for kw in criteria.material_keywords:
                or_parts.append("(t.desc LIKE ?)")
                params.append(f"%{kw}%")
            wheres.append("(" + " OR ".join(or_parts) + ")")



    # ── 罕贵度 ──
    rarity_filter = None
    if criteria.rarity or criteria.rarities:
        joins.append("LEFT JOIN md_rarity r ON d.id = r.card_id")
        rarity_parts = []
        if criteria.rarity:
            rarity_parts.append("r.rarity = ?")
            params.append(criteria.rarity.upper())
        if criteria.rarities:
            placeholders = ",".join(["?"] * len(criteria.rarities))
            rarity_parts.append(f"r.rarity IN ({placeholders})")
            params.extend([r.upper() for r in criteria.rarities])
        if rarity_parts:
            wheres.append("(" + " OR ".join(rarity_parts) + ")")
        rarity_filter = True

    # ── 禁限状态 ──
    if criteria.banlist_status or criteria.banlist_statuses:
        if "LEFT JOIN md_rarity r ON d.id = r.card_id" not in joins:
            joins.append("LEFT JOIN md_rarity r ON d.id = r.card_id")
        ban_parts = []
        if criteria.banlist_status:
            mapped = BANLIST_STATUS_MAP.get(criteria.banlist_status, criteria.banlist_status)
            ban_parts.append("r.status = ?")
            params.append(mapped)
        if criteria.banlist_statuses:
            placeholders = ",".join(["?"] * len(criteria.banlist_statuses))
            ban_parts.append(f"r.status IN ({placeholders})")
            params.extend([BANLIST_STATUS_MAP.get(s, s) for s in criteria.banlist_statuses])
        if ban_parts:
            wheres.append("(" + " OR ".join(ban_parts) + ")")

    # ── 卡包 ──
    if criteria.pack_name or criteria.pack_type:
        joins.append("LEFT JOIN md_card_packs p ON d.id = p.card_id")
        if criteria.pack_name:
            wheres.append("p.pack_name LIKE ?")
            params.append(f"%{criteria.pack_name}%")
        if criteria.pack_type:
            wheres.append("p.pack_type = ?")
            params.append(criteria.pack_type.lower())

    # ── 特有标记位 ──
    flag_checks = {
        TYPE_TUNER: criteria.is_tuner,
        TYPE_FLIP: criteria.is_flip,
        TYPE_TOON: criteria.is_toon,
        TYPE_SPIRIT: criteria.is_spirit,
        TYPE_UNION: criteria.is_union,
        TYPE_GEMINI: criteria.is_gemini,
        TYPE_PENDULUM: criteria.is_pendulum,
    }
    for mask, val in flag_checks.items():
        if val is True:
            wheres.append("(d.type & ?) != 0")
            params.append(mask)
        elif val is False:
            wheres.append("(d.type & ?) = 0")
            params.append(mask)

    # 有效果（非通常怪兽）
    if criteria.has_effect is True:
        wheres.append("(d.type & ?) != 0")
        params.append(TYPE_EFFECT)
    elif criteria.has_effect is False:
        wheres.append(
            "(d.type & ?) = 0 AND (d.type & ?) = 0"
        )
        params.extend([TYPE_EFFECT, TYPE_NORMAL])

    # 特殊召唤限制
    if criteria.cannot_be_special_summoned is not None:
        if criteria.cannot_be_special_summoned:
            wheres.append("t.desc LIKE ?")
            params.append("%不能特殊召唤%")
        else:
            wheres.append("t.desc NOT LIKE ?")
            params.append("%不能特殊召唤%")

    if criteria.cannot_be_normal_summoned is not None:
        if criteria.cannot_be_normal_summoned:
            wheres.append("t.desc LIKE ?")
            params.append("%不能通常召唤%")
        else:
            wheres.append("t.desc NOT LIKE ?")
            params.append("%不能通常召唤%")

    # ── category（官方效果分类位掩码） ──
    if criteria.category is not None:
        wheres.append("(d.category & ?) != 0")
        params.append(criteria.category)

    # ── setcode（单个） ──
    if criteria.setcode is not None and criteria.setcode > 0:
        _add_setcode_filter(wheres, params, [criteria.setcode])

    # ── setcodes（多个，OR关系） ──
    if criteria.setcodes:
        valid = [sc for sc in criteria.setcodes if sc > 0]
        if valid:
            _add_setcode_filter(wheres, params, valid)

    # ── 构建 SQL ──
    from_sql = from_clause
    for j in joins:
        from_sql += " " + j

    where_sql = ""
    if wheres:
        where_sql = "WHERE " + " AND ".join(wheres)

    # 排序
    order_sql = ""
    if criteria.order_by:
        col = criteria.order_by
        col_map = {
            "name": "t.name",
            "atk": "d.atk",
            "level": "(d.level & 0xFF)",
            "id": "d.id",
        }
        order_col = col_map.get(col, "d.id")
        direction = "DESC" if criteria.order_desc else "ASC"
        order_sql = f" ORDER BY {order_col} {direction}"

    limit_sql = ""
    if criteria.limit > 0:
        limit_sql = f" LIMIT {criteria.limit}"
        if criteria.offset > 0:
            limit_sql += f" OFFSET {criteria.offset}"
    elif criteria.limit == 0:
        # limit=0 表示无限制，返回全部匹配结果
        pass
    else:
        # 默认 limit
        limit_sql = f" LIMIT {criteria.limit if criteria.limit > 0 else 100}"

    sql = f"SELECT {', '.join(select_cols)} {from_sql} {where_sql}{order_sql}{limit_sql}"

    try:
        cur = conn.execute(sql, params)
        return [row[0] for row in cur.fetchall()]
    except sqlite3.OperationalError as e:
        # 如果 SQL 失败，打印调试信息并返回空
        import sys
        print(f"[card_search] SQL error: {e}", file=sys.stderr)
        print(f"[card_search] SQL: {sql}", file=sys.stderr)
        print(f"[card_search] Params: {params}", file=sys.stderr)
        return []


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


def _python_filter(
    card: "Card",
    criteria: CardSearchCriteria,
    string_table=None,
) -> bool:
    """在 Python 层对 Card 对象做进一步筛选（SQL 无法完成的过滤）。

    Args:
        card: Card 对象
        criteria: 搜索条件
        string_table: StringTable 实例（用于字段名解析）

    Returns:
        True 表示通过筛选
    """
    # ── 效果文本正则 ──
    if criteria.effect_regex:
        text = card.effect_text + (card.pendulum_effect or "")
        if not re.search(criteria.effect_regex, text):
            return False

    # ── 字段/系列 ──
    if criteria.archetype:
        archetype = criteria.archetype
        found = False
        # 检查 Card 的 archetypes 集合
        for arch in card.archetypes:
            if archetype in arch or arch in archetype:
                found = True
                break
        # 也检查 effect_text 中的「」引用
        if not found and f"「{archetype}」" in card.effect_text:
            found = True
        if not found:
            return False

    # ── 效果文本关键词（如果 SQL 层已经处理，这里可做二次精确过滤） ──
    if criteria.effect_keywords and criteria.effect_keyword_mode.upper() == "AND":
        text = card.effect_text + (card.pendulum_effect or "")
        for kw in criteria.effect_keywords:
            if kw not in text:
                return False

    # ── 种族关键词（SQL 已筛选，这里确保不会因同名字段误匹配） ──
    # （SQL 层面已精确处理，无需额外检查）

    # ── 禁限状态中文映射 ──
    # （SQL 层已处理，无需额外检查）

    return True
