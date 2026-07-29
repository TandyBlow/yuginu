"""_filters_b — 由 card_search.py 拆出"""


from ._constants import TYPE_TUNER, TYPE_FLIP, TYPE_TOON, TYPE_SPIRIT, TYPE_UNION, TYPE_GEMINI, TYPE_PENDULUM, TYPE_EFFECT, TYPE_NORMAL, BANLIST_STATUS_MAP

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


def _apply_rarity_pack_filters(wheres, params, joins, criteria):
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


def _apply_flag_setcode_filters(wheres, params, joins, criteria):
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
