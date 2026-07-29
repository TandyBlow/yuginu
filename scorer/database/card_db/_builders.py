"""_builders — 由 card_db.py 拆出"""


from model.card import Card, CardType, MonsterType, SpellType, TrapType
from ._constants import ATTRIBUTE_MAP, RACE_MAP, TYPE_CONTINUOUS, TYPE_COUNTER, TYPE_EFFECT, TYPE_EQUIP, TYPE_FIELD, TYPE_FLIP, TYPE_FUSION, TYPE_GEMINI, TYPE_LINK, TYPE_MONSTER, TYPE_NORMAL, TYPE_PENDULUM, TYPE_QUICKPLAY, TYPE_RITUAL, TYPE_SPELL, TYPE_SPIRIT, TYPE_SYNCHRO, TYPE_TOON, TYPE_TRAP, TYPE_TRAP_MONSTER, TYPE_TUNER, TYPE_UNION, TYPE_XYZ

def _impl__build_card(self, cid: int, name: str, type_val: int,
                    atk_raw: int, def_raw: int, level_raw: int,
                    race_code: int, attr_code: int,
                    desc: str, pend_effect: str, setcode: int):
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
    
    ritual_spell_required, treated_as_name, named_refs, field_refs, cannot_be_ss, cannot_be_ns, inferred_spirit, field_slot_limits, cond_self_destruct, summon_freq, equipment_cap = self._extract_text_inferred(desc, name, archetypes, monster_type, is_spirit)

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


def _impl__normalize_atk(raw: int, monster_type):
    if raw < 0: return None
    return raw


def _impl__normalize_def(raw: int, monster_type):
    if monster_type == MonsterType.LINK: return None
    if raw < 0: return None
    return raw
