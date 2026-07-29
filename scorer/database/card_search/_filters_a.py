"""_filters_a — 由 card_search.py 拆出"""


from ._constants import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP, TYPE_XYZ, TYPE_LINK, TYPE_PENDULUM, ATTRIBUTE_MAP, RACE_MAP

def _apply_name_type_filters(wheres, params, joins, criteria):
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


def _apply_attribute_level_filters(wheres, params, joins, criteria):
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


def _apply_atk_effect_filters(wheres, params, joins, criteria):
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
