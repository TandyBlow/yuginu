"""
database/card_db.py — 从 cards.cdb 和 strings.conf 加载卡片数据
"""

import sqlite3
import re
from dataclasses import dataclass, field
from typing import Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, TrapType, Effect,
    TriggerCondition, FrequencyRestriction, TimingWord, TargetType,
    SummonOrigin, AtomEffect, CostAtom, Lock, ScopeCondition,
    TriggerConstraint, CompoundTrigger, AlternativeTrigger,
    ConditionalSelfDestruct,
)
from .card_search import (
    CardSearchCriteria, search_cards, _python_filter,
)


# —————— 位掩码常量 ——————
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


class StringTable:
    """解析 strings.conf"""
    
    def __init__(self, path: str):
        self.setnames: dict[int, str] = {}
        self._parse(path)
    
    def _parse(self, path: str):
        """解析 !setname 行"""
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("!setname"):
                    # 格式: !setname 0xXXX 字段名
                    m = re.match(r'!setname\s+(0x[0-9a-fA-F]+)\s+(.+)', line)
                    if m:
                        code = int(m.group(1), 16)
                        name_part = m.group(2)
                        # 取第一个名字（|分隔多个）
                        name = name_part.split("|")[0].split("\t")[0].strip()
                        self.setnames[code] = name
    
    def get_setname(self, setcode: int) -> str:
        return self.setnames.get(setcode, "")
    
    def get_setnames(self) -> dict[int, str]:
        return self.setnames.copy()


@dataclass
class RawCardData:
    id: int
    ot: int
    alias: int
    setcode: int
    type_val: int
    atk_raw: int
    def_raw: int
    level_raw: int
    race: int
    attribute: int
    category: int
    name: str = ""
    desc: str = ""
    pendulum_effect: str = ""


class CardDatabase:
    """卡片数据库"""
    
    def __init__(self, cdb_path: str, strings_conf_path: str):
        self.conn = sqlite3.connect(cdb_path)
        self.string_table = StringTable(strings_conf_path)
        self._cache: dict[int, Card] = {}
    
    def resolve_alias(self, card_id: int) -> int:
        cur = self.conn.execute("SELECT alias FROM datas WHERE id=?", (card_id,))
        row = cur.fetchone()
        if row and row[0] != 0:
            return row[0]
        return card_id
    
    def get_card_raw(self, card_id: int) -> Optional[RawCardData]:
        """根据卡号获取卡片原始数据"""
        cur = self.conn.execute(
            "SELECT d.id, d.ot, d.alias, d.setcode, d.type, d.atk, d.def, "
            "d.level, d.race, d.attribute, d.category, "
            "t.name, t.desc, t.str1 "
            "FROM datas d LEFT JOIN texts t ON d.id=t.id "
            "WHERE d.id=?", (card_id,)
        )
        row = cur.fetchone()
        if not row:
            return None
        return RawCardData(
            id=row[0], ot=row[1], alias=row[2], setcode=row[3],
            type_val=row[4], atk_raw=row[5], def_raw=row[6],
            level_raw=row[7], race=row[8], attribute=row[9],
            category=row[10], name=row[11] or "", desc=row[12] or "",
            pendulum_effect=row[13] or ""
        )
    
    def get_archetypes(self, setcode: int) -> set[str]:
        """从 setcode 查询字段名集合"""
        archetypes = set()
        codes = self.string_table.get_setnames()
        for sc, name in codes.items():
            if setcode & sc:
                archetypes.add(name)
        return archetypes
    
    def get_card(self, card_id: int) -> Optional[Card]:
        """获取卡片（含别名解析+缓存）"""
        card_id = self.resolve_alias(card_id)
        if card_id in self._cache:
            return self._cache[card_id]
        
        card = self._load_card(card_id)
        if card:
            self._cache[card_id] = card
        return card
    
    def _load_card(self, card_id: int) -> Optional[Card]:
        cur = self.conn.execute(
            "SELECT d.id, d.ot, d.alias, d.setcode, d.type, d.atk, d.def, "
            "d.level, d.race, d.attribute, d.category, "
            "t.name, t.desc, t.str1 "
            "FROM datas d LEFT JOIN texts t ON d.id=t.id "
            "WHERE d.id=?",
            (card_id,)
        )
        row = cur.fetchone()
        if not row:
            return None
        
        type_val = row[4]
        atk_raw = row[5]
        def_raw = row[6]
        level_raw = row[7]
        race_code = row[8]
        attr_code = row[9]
        name = row[11] or ""
        desc = row[12] or ""
        pend_effect = row[13] or ""
        
        return self._build_card(
            card_id, name, type_val, atk_raw, def_raw, level_raw,
            race_code, attr_code, desc, pend_effect, row[3]  # setcode
        )
    
    def _build_card(self, cid: int, name: str, type_val: int,
                    atk_raw: int, def_raw: int, level_raw: int,
                    race_code: int, attr_code: int,
                    desc: str, pend_effect: str, setcode: int) -> Card:
        """从原始数据构建Card对象"""
        
        # 卡片大类
        if type_val & TYPE_MONSTER:
            card_type = CardType.MONSTER
        elif type_val & TYPE_SPELL:
            card_type = CardType.SPELL
        elif type_val & TYPE_TRAP:
            card_type = CardType.TRAP
        else:
            card_type = CardType.MONSTER  # fallback
        
        # 怪兽子类型
        monster_type = None
        spell_type = None
        trap_type = None
        
        if card_type == CardType.MONSTER:
            if type_val & TYPE_LINK: monster_type = MonsterType.LINK
            elif type_val & TYPE_XYZ: monster_type = MonsterType.XYZ
            elif type_val & TYPE_SYNCHRO: monster_type = MonsterType.SYNCHRO
            elif type_val & TYPE_FUSION: monster_type = MonsterType.FUSION
            elif type_val & TYPE_RITUAL: monster_type = MonsterType.RITUAL
            elif type_val & TYPE_PENDULUM:
                if type_val & TYPE_NORMAL:
                    monster_type = MonsterType.NORMAL
                else:
                    monster_type = MonsterType.PENDULUM
            elif type_val & TYPE_EFFECT: monster_type = MonsterType.EFFECT
            elif type_val & TYPE_NORMAL: monster_type = MonsterType.NORMAL
            else: monster_type = MonsterType.EFFECT
        elif card_type == CardType.SPELL:
            if type_val & TYPE_QUICKPLAY: spell_type = SpellType.QUICKPLAY
            elif type_val & TYPE_RITUAL: spell_type = SpellType.RITUAL
            elif type_val & TYPE_CONTINUOUS: spell_type = SpellType.CONTINUOUS
            elif type_val & TYPE_EQUIP: spell_type = SpellType.EQUIP
            elif type_val & TYPE_FIELD: spell_type = SpellType.FIELD
            else: spell_type = SpellType.NORMAL
        elif card_type == CardType.TRAP:
            if type_val & TYPE_COUNTER: trap_type = TrapType.COUNTER
            elif type_val & TYPE_CONTINUOUS: trap_type = TrapType.CONTINUOUS
            else: trap_type = TrapType.NORMAL
        
        # ATK/DEF
        atk = self._normalize_atk(atk_raw, monster_type)
        def_ = self._normalize_def(def_raw, monster_type)
        
        # 等级/阶级/灵摆刻度/LINK
        level = None
        rank = None
        link_rating = None
        pendulum_scale = None
        
        level_or_rank = level_raw & 0xFF
        if monster_type == MonsterType.LINK:
            link_rating = level_or_rank
        elif monster_type == MonsterType.XYZ:
            rank = level_or_rank
        else:
            level = level_or_rank if level_or_rank > 0 else None
        
        if type_val & TYPE_PENDULUM:
            left_scale = (level_raw >> 24) & 0xFF
            right_scale = (level_raw >> 16) & 0xFF
            pendulum_scale = left_scale or right_scale
        
        # 链接箭头
        link_arrows = set()
        link_arrow_count = 0
        if monster_type == MonsterType.LINK and def_raw > 0:
            arrow_map = {
                0x1: "↙", 0x2: "↓", 0x4: "↘",
                0x8: "←", 0x20: "→",
                0x40: "↖", 0x80: "↑", 0x100: "↗",
            }
            for mask, arrow in arrow_map.items():
                if def_raw & mask:
                    link_arrows.add(arrow)
            link_arrow_count = len(link_arrows)
        
        # 属性
        attribute = ""
        for mask, attr_name in sorted(ATTRIBUTE_MAP.items(), reverse=True):
            if attr_code & mask:
                attribute = attr_name
                break
        
        # 种族
        race = RACE_MAP.get(race_code, "")
        
        # 特性标记
        is_tuner = bool(type_val & TYPE_TUNER)
        is_gemini = bool(type_val & TYPE_GEMINI)
        is_spirit = bool(type_val & TYPE_SPIRIT)
        is_flip = bool(type_val & TYPE_FLIP)
        is_toon = bool(type_val & TYPE_TOON)
        is_union = bool(type_val & TYPE_UNION)
        is_trap_monster = bool(type_val & TYPE_TRAP_MONSTER)
        
        # 字段（setcode是64位整数，每16位一组，最多4个字段）
        archetypes = set()
        for i in range(4):
            sc = (setcode >> (16 * i)) & 0xFFFF
            if sc == 0:
                continue
            archetype_name = self.string_table.setnames.get(sc, "")
            if archetype_name:
                archetypes.add(archetype_name)
        
        # 仪式魔法卡名
        ritual_spell_required = ""
        rm = re.search(r'「([^」]+)」降临', desc)
        if rm:
            ritual_spell_required = rm.group(1)
        
        # 卡名替代
        treated_as_name = ""
        tm = re.search(r'(?:这张卡的)?卡名(?:只要在[^存]*存在)?当作「([^」]+)」使用', desc)
        if tm:
            treated_as_name = tm.group(1)
        
        # P44-GAP-4: named_references from cost_text too
        # extract cost_text by finding effects with cost patterns
        cost_text = ''
        for line in desc.split(chr(10)):
            if re.search(r'(?:解放|丢弃|送去墓地|除外|回到手卡).{0,10}才能发动', line):
                cost_text += line
        
        # named_references（出现在「」中的卡名引用，扫描完整文本含cost_text）
        named_refs = set()
        field_refs = set()
        full_text = desc + cost_text
        for ref_match in re.finditer(r'「([^」]+)」', full_text):
            ref_name = ref_match.group(1)
            if ref_name == name or ref_name == ritual_spell_required:
                continue
            # 检查是否是字段名
            is_archetype = any(ref_name in an for an in archetypes) or \
                           any(ref_name in sn for sn in self.string_table.setnames.values())
            if is_archetype:
                field_refs.add(ref_name)
            else:
                named_refs.add(ref_name)
        
        # cannot_be_special_summoned / cannot_be_normal_summoned
        cannot_be_ss = "不能特殊召唤" in desc
        cannot_be_ns = "不能通常召唤" in desc
        
        # 效果文本推断Spirit（P41-2）
        # 使用正则模式匹配Spirit特征：结束阶段自动回手
        inferred_spirit = False
        if not is_spirit and monster_type in (MonsterType.EFFECT, MonsterType.NORMAL):
            spirit_patterns = [
                # 模式1：结束阶段回手 + 自身（经典Spirit模式）
                r'(?:这张卡|此卡).{0,20}(?:召唤|反转|特殊召唤)的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
                # 模式2：特殊召唤的回合结束阶段回手（仪式Spirit）
                r'(?:这张卡|此卡)特殊召唤的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
                # 模式3：召唤·反转的回合结束阶段回手（下级灵魂）
                r'(?:这张卡|此卡)召唤·反转的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
                # 模式4：不能特殊召唤 + 结束阶段回手（早期Spirit）
                r'这张卡不能特殊召唤.*?(?:这张卡|此卡).{0,10}(?:召唤|反转)的回合的结束阶段发动.*回到持有者手卡',
                # 模式5："自己结束阶段发动"简短句式——早期Spirit效果文本中省去召唤条件提及
                r'自己结束阶段发动[。．.].*(?:这张卡|此卡)回到持有者手卡',
            ]
            inferred_spirit = any(re.search(pat, desc) for pat in spirit_patterns)

        # P50-ARCH-1: field_slot_limits——字段级场上数量锁
        # "「XX」怪兽在场上只能有N只表侧表示存在"
        field_slot_limits: dict[str, int] = {}
        for fl_match in re.finditer(r'「([^」]+)」(?:怪兽)?在(?:自己)?场上只能有(\d+)[张只]表侧表示存在', desc):
            field_slot_limits[fl_match.group(1)] = int(fl_match.group(2))

        # P50-ARCH-1: conditional_self_destruct——状态条件自毁
        # "没有场地魔法卡表侧表示存在的场合这张卡破坏"
        cond_self_destruct = None
        csd_match = re.search(r'没有(.{0,30})(?:的场合|时).{0,5}这张卡破坏', desc)
        if csd_match and '才能发动' not in desc:
            cond_desc = csd_match.group(1).strip()
            required_state = "FIELD_SPELL_ABSENT"
            if '场地魔法' in cond_desc:
                required_state = "FIELD_SPELL_ABSENT"
            elif re.search(r'怪兽|魔法|陷阱', cond_desc):
                required_state = "FIELD_SPECIFIC_CARD_ABSENT"
            is_rule = '不进入连锁' not in desc
            cond_self_destruct = ConditionalSelfDestruct(
                condition_desc=cond_desc,
                required_state_type=required_state,
                is_rule_destroy=is_rule,
                is_self_triggered=True,
                can_be_prevented_by_player=('场地魔法' in cond_desc),
            )

        # P49-FIX-4: summon_frequency_restriction——召唤频率限制
        # "自己对「XX」1回合只能有1次特殊召唤" / "「XX」1回合只能有1次特殊召唤"
        summon_freq = FrequencyRestriction.SUMMON_FREQ_NONE
        if re.search(r'(?:自己对)?「[^」]+」1回合只能有1次特殊召唤', desc):
            summon_freq = FrequencyRestriction.SUMMON_FREQ_HARD_OPT_PER_TURN
        elif re.search(r'「[^」]+」在决斗中只能有1次特殊召唤', desc):
            summon_freq = FrequencyRestriction.SUMMON_FREQ_HARD_OPT_DUEL

        # P29: equipment_cap——装备上限限制
        # "「XX」在场上只能有1张表侧表示存在"或"只能装备1张「XX」"
        equipment_cap: dict[str, int] = {}
        for ec_match in re.finditer(r'只能装备(\d+)张?「([^」]+)」', desc):
            equipment_cap[ec_match.group(2)] = int(ec_match.group(1))
        for ec_match in re.finditer(r'「([^」]+)」在(?:自己|场上).{0,10}只能有(\d+)张', desc):
            equipment_cap[ec_match.group(1)] = int(ec_match.group(2))

        card = Card(
            id=cid, name=name, card_type=card_type,
            monster_type=monster_type, spell_type=spell_type, trap_type=trap_type,
            attribute=attribute, race=race, level=level, rank=rank,
            link_rating=link_rating, link_arrows=link_arrows,
            link_arrow_count=link_arrow_count,
            pendulum_scale=pendulum_scale, atk=atk, def_=def_,
            effect_text=desc, pendulum_effect=pend_effect if pendulum_scale is not None else '',
            archetypes=archetypes,
            named_references=named_refs,
            field_references=field_refs,
            is_tuner=is_tuner, is_gemini=is_gemini, is_spirit=is_spirit,
            inferred_spirit=inferred_spirit,
            is_flip=is_flip, is_toon=is_toon, is_union=is_union,
            is_trap_monster=is_trap_monster,
            ritual_spell_required=ritual_spell_required,
            treated_as_name=treated_as_name,
            cannot_be_special_summoned=cannot_be_ss,
            cannot_be_normal_summoned=cannot_be_ns,
            field_slot_limits=field_slot_limits,
            conditional_self_destruct=cond_self_destruct,
            summon_frequency_restriction=summon_freq,
            equipment_cap=equipment_cap,
        )
        return card
    
    @staticmethod
    @staticmethod
    def _normalize_atk(raw: int, monster_type) -> Optional[int]:
        if raw < 0: return None
        return raw
    
    @staticmethod
    def _normalize_def(raw: int, monster_type) -> Optional[int]:
        if monster_type == MonsterType.LINK: return None
        if raw < 0: return None
        return raw
    
    def get_card_by_name(self, name: str) -> Optional[Card]:
        """根据卡名查找卡片"""
        cur = self.conn.execute(
            "SELECT d.id FROM datas d JOIN texts t ON d.id=t.id WHERE t.name=?",
            (name,)
        )
        row = cur.fetchone()
        if row:
            return self.get_card(row[0])
        return None
    
    def load_deck(self, deck_path: str) -> list[Card]:
        """
        加载卡组文件（YDK格式或每行一个卡号）
        返回 Card 对象列表
        """
        cards = []
        with open(deck_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or line.startswith("!"):
                    continue
                try:
                    card_id = int(line)
                    card = self.get_card(card_id)
                    if card:
                        cards.append(card)
                except ValueError:
                    # 可能是卡名，跳过
                    pass
        return cards
    
    def load_deck_by_names(self, names: list[str]) -> list[Card]:
        """根据卡名列表加载卡组"""
        cards = []
        for name in names:
            card = self.get_card_by_name(name)
            if card:
                cards.append(card)
        return cards

    # ————————————————————————————————————————
    #  多维度卡片搜索
    # ————————————————————————————————————————

    def search(self, criteria: CardSearchCriteria) -> list[Card]:
        """多维度搜索卡片。

        支持从属性、种族、星级、字段、效果文本、罕贵度、卡包等任意维度组合搜索。

        Args:
            criteria: CardSearchCriteria 搜索条件对象

        Returns:
            匹配的 Card 对象列表（最多 criteria.limit 个）

        示例:
            db.search(CardSearchCriteria(attribute="炎", race="龙族", level=4))
            db.search(CardSearchCriteria(effect_keywords=["破坏", "抽卡"], card_type="monster"))
            db.search(CardSearchCriteria(rarity="UR", archetype="青眼"))
        """
        # 0. 预处理：将 archetype 转换为 setcodes（用于 SQL 精确过滤）
        #    同时将英文别名转为中文名（用于 Python 层过滤）
        if criteria.archetype and not criteria.setcodes:
            upper = criteria.archetype.upper()
            if upper in self._ARCHETYPE_ALIASES:
                criteria.archetype = self._ARCHETYPE_ALIASES[upper]
            codes = self._find_setcodes(criteria.archetype)
            if codes:
                criteria.setcodes = codes

        # 1. SQL 层高效筛选 card_id 列表
        card_ids = search_cards(self.conn, criteria)

        # 2. Python 层精细过滤（正则、字段名等 SQL 不便处理的条件）
        cards: list[Card] = []
        for cid in card_ids:
            card = self.get_card(cid)
            if card is None:
                continue
            if _python_filter(card, criteria, self.string_table):
                cards.append(card)
            # 达到 limit 后停止（limit=0 表示无限制）
            if criteria.limit > 0 and len(cards) >= criteria.limit:
                break

        return cards

    # 常见英中字段名映射（英文名 → 中文 setname）
    _ARCHETYPE_ALIASES: dict[str, str] = {
        'HERO': '英雄',
        'E-HERO': '元素英雄',
        'D-HERO': '命运英雄',
        'EVIl HERO': '邪心英雄',
        'M-HERO': '假面英雄',
        'V-HERO': '幻影英雄',
        'X-HERO': '特异英雄',
        'BLUE-EYES': '青眼',
        'RED-EYES': '真红眼',
        'DARK MAGICIAN': '黑魔术',
        'CYBERSE': '电子界',
        'CODE TALKER': '码语者',
        'SKY STRIKER': '闪刀',
        'SHADDOLL': '影依',
        'DRAGONMAID': '龙女仆',
        'SALAMANGREAT': '转生炎兽',
        'ORCUST': '自奏圣乐',
        'THUNDER DRAGON': '雷龙',
        'ALTERGEIST': '幻变骚灵',
        'TRICKSTAR': '淘气仙星',
        'PRANK-KIDS': '调皮宝贝',
        'TRI-BRIGADE': '铁兽战线',
        'DRYTRON': '龙辉巧',
        'SWORDSOUL': '相剑',
        'FLOOWANDEREEZE': '随风旅鸟',
        'EXOSISTER': '救祓少女',
        'LABRYNTH': '白银城',
        'PUNK': '朋.克.',
        'THERION': '兽带斗神',
        'SPRIGHT': '卫星闪灵',
        'TEARLAMENT': '珠泪哀歌族',
        'KASHTIRA': '俱舍怒威族',
        'PURELY': '纯爱妖精',
        'RESCUE-ACE': '救援王牌',
        'VANQUISH SOUL': '对击斗魂',
        'SNAKE-EYE': '蛇眼',
        'YUBEL': '尤贝尔',
        'CENTUR-ION': '百夫长',
        'TENPAI': '天杯龙',
        'MEMENTO': '莫忘',
        'MELODIOUS': '幻奏',
        'SPEEDROID': '疾行机人',
        'PREDAPLANT': '捕食植物',
        'PHANTOM KNIGHTS': '幻影骑士团',
        'RAIDRAPTOR': '急袭猛禽',
        'PERFORMAPAL': '娱乐伙伴',
        'MAGICIAN': '魔术师',
        'ODD-EYES': '异色眼',
        'SUPERHEAVY SAMURAI': '超重武者',
        'LYRILUSC': '抒情歌鸲',
        'LUNALIGHT': '月光',
        'WINDWITCH': '风魔女',
        'MAYAKASHI': '魔妖',
        'SHIRANUI': '不知火',
        'VENDREAD': '复仇死者',
        'SUBTERROR': '地中族',
        'KRAWLER': '机界虫',
        'MEKK-KNIGHT': '机界骑士',
        'KNIGHTMARE': '梦幻崩界',
        'WORLD LEGACY': '星遗物',
        'ZOMBIE': '不死',
    }

    def _find_setcodes(self, archetype_name: str) -> list[int]:
        """在 strings.conf 中查找字段名对应的所有 setcode 值（含子字段）。

        支持精确匹配、子串匹配和常见别名。
        返回所有匹配的 setcode（16位），用于 SQL 层精确过滤。
        同时包含子字段：搜索"英雄"会匹配"元素英雄"、"命运英雄"等。
        """
        codes: list[int] = []
        lookup = archetype_name
        # 0. 别名映射
        upper = archetype_name.upper()
        if upper in self._ARCHETYPE_ALIASES:
            lookup = self._ARCHETYPE_ALIASES[upper]
        # 1. 查找所有匹配的 setcode（精确 + 子串）
        for code, name in self.string_table.setnames.items():
            if name == lookup or lookup in name or name in lookup:
                codes.append(code)
        # 2. 返回结果（可能为空）
        return codes

    def search_ids(self, criteria: CardSearchCriteria) -> list[int]:
        """多维度搜索，只返回 card_id 列表（不构建 Card 对象，更快）。

        适合只需要卡号、不需要完整 Card 数据的场景（如统计、去重）。
        """
        return search_cards(self.conn, criteria)

    def get_all_cards(self) -> list[Card]:
        """获取数据库中全部卡片（慎用，约 14000+ 张）。

        适合需要全量遍历的场景。返回 Card 对象列表。
        """
        cur = self.conn.execute("SELECT id FROM datas ORDER BY id")
        cards = []
        for row in cur:
            card = self.get_card(row[0])
            if card:
                cards.append(card)
        return cards

    def search_quick(self,
                     name: Optional[str] = None,
                     card_type: Optional[str] = None,
                     attribute: Optional[str] = None,
                     race: Optional[str] = None,
                     level: Optional[int] = None,
                     atk_min: Optional[int] = None,
                     atk_max: Optional[int] = None,
                     archetype: Optional[str] = None,
                     effect_keyword: Optional[str] = None,
                     rarity: Optional[str] = None,
                     pack_name: Optional[str] = None,
                     limit: int = 100,
                     ) -> list[Card]:
        """快捷搜索：无需构建 CardSearchCriteria 对象，直接传参。

        适合交互式/命令行快速查询。参数与 CardSearchCriteria 一致。

        示例:
            db.search_quick(attribute="光", race="龙族", level=8)
            db.search_quick(effect_keyword="不能成为效果的对象", rarity="UR")
        """
        # 处理 effect_keyword → effect_keywords
        effect_kws = [effect_keyword] if effect_keyword else None

        return self.search(CardSearchCriteria(
            name=name,
            card_type=card_type,
            attribute=attribute,
            race=race,
            level=level,
            atk_min=atk_min,
            atk_max=atk_max,
            archetype=archetype,
            effect_keywords=effect_kws,
            rarity=rarity,
            pack_name=pack_name,
            limit=limit,
        ))
