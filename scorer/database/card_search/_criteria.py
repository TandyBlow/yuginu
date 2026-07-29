"""_criteria — 由 card_search.py 拆出"""


from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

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
