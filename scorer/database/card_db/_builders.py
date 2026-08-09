from model.card import Card
from ._constants import ATTRIBUTE_MAP, LINK_ARROW_MAP, RACE_MAP, TYPE_LINK, TYPE_PENDULUM, TYPE_XYZ

def _impl__build_card(self, cid: int, cname: str, ctype: int,
                    catk: int, cdef: int, clevel: int,
                    crace: int, cattr: int,
                    cdesc: str, cpend: str, csetcode: int):
    """从原始数据构建Card对象"""

    # 等级/阶级/灵摆刻度/LINK（clevel 原始 level 字段：低8位=等级/阶级/LINK数，高8位=灵摆刻度）
    crank = None
    clink = None
    cplevel = None

    if ctype & TYPE_PENDULUM:
        # 灵摆刻度取原始高字节——须在下面低字节覆盖 clevel 之前提取
        cplevel = (clevel >> 24) & 0xFF

    temp = clevel & 0xFF
    if ctype & TYPE_LINK:
        clink = temp
        clevel = None
    elif ctype & TYPE_XYZ:
        crank = temp
        clevel = None
    else:
        clevel = temp if temp > 0 else None

    # 链接箭头
    link_arrows = set()
    if ctype & TYPE_LINK:
        for mask, arrow in LINK_ARROW_MAP.items():
            if cdef & mask:
                link_arrows.add(arrow)

    # 属性
    _attr_name = ATTRIBUTE_MAP.get(cattr, "")
    attribute = {_attr_name}

    # 种族
    _race_name = RACE_MAP.get(crace, "")
    race = {_race_name}

    # 字段（setcode是64位整数，每16位一组，最多4个字段）
    archetypes = set()
    for i in range(4):
        sc = (csetcode >> (16 * i)) & 0xFFFF
        if sc == 0:
            continue
        archetype_name = self.string_table.setnames.get(sc, "")
        if archetype_name:
            archetypes.add(archetype_name)

    ritual_spell_required, treated_as_name, named_refs, field_refs, cannot_be_ss, cannot_be_ns, field_slot_limits, cond_self_destruct, summon_freq, equipment_cap = self._extract_text_inferred(cdesc, cname, archetypes)
    declaration_atoms = self._build_declaration_atoms(ritual_spell_required, treated_as_name, named_refs, field_refs, cannot_be_ss, cannot_be_ns, field_slot_limits, cond_self_destruct, summon_freq, equipment_cap)

    card = Card(
        id=cid, name=cname, card_type=ctype,
        attribute=attribute, race=race, level=clevel, rank=crank,
        link_rating=clink, link_arrows=link_arrows,
        pendulum_scale=cplevel, atk=catk, def_=cdef,
        effect_text=cdesc, pendulum_effect=cpend if cplevel is not None else '',
        archetypes=archetypes,
        declaration_atoms=declaration_atoms,
    )
    return card
