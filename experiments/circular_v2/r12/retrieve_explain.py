"""Chinese explanations for discovered routes."""

_ASSUMP_ZH = {
    "free_chain_window": "处于自由连锁时点（可主动发动）",
    "any_activation_creates_chain": "任意玩家发动卡/效果形成连锁",
    "normal_summon_window": "通常召唤/盖放怪兽时",
    "any_special_summon_window": "特殊召唤怪兽时",
    "battle_can_occur": "进入战斗阶段",
    "material_use_window": "作为素材使用怪兽时",
    "normal_draw_step": "通常抽卡阶段",
    "turn_end": "回合结束时",
    "battle_destroy_window": "战斗破坏时",
    "in_hand": "该卡在手牌",
    "normal_summon": "通常召唤该卡",
    "set_to_szone": "将该卡盖放到魔陷区",
    "field_spell_activate": "发动场地魔法",
    "card_in_deck": "该卡在卡组中",
    "wait_one_turn_for_trap": "盖放后等待1回合（陷阱通常规则）",
    "matching_card_exists": "场上/手牌存在符合条件的卡",
    "placed_by_transform": "已由效果送给对方",
    "opponent_card_on_field": "对方场上有该卡",
    "opponent_card_in_szone": "对方后场有该卡",
    "opponent_field_spell": "对方发动场地魔法",
    "any_card_in_own_hand": "自己手牌有任意卡",
    "any_card_in_own_deck": "自己卡组有任意卡",
    "own_field_card_available": "自己场上有怪兽/卡",
    "opponent_initial_hand_nonempty": "对方初始手牌非空",
    "opponent_field_card_available": "对方场上有卡",
}


def explain_route(route):
    name = route.get("target_card_name") or route.get("target_card_id")
    parts = ["目标「%s」效果 %s（%s）：" % (
        name, route.get("effect_id"), route.get("effect_kind"))]
    for r in route.get("requirements") or ():
        ch = r.get("chosen") or {}
        g = r.get("goal") or {}
        gk = g.get("kind")
        if ch.get("transform"):
            tr = ch["transform"]
            p = ch.get("provider") or {}
            parts.append("需要%s；由我方「%s」(效果%s)把「%s」(效果%s)送到对方侧" % (
                _goal_zh(g), tr.get("card_name") or tr.get("card_id"),
                tr.get("effect_id"), p.get("card_name") or p.get("card_id"),
                p.get("effect_id")))
        elif ch.get("provider"):
            p = ch["provider"]
            parts.append("需要%s；可由「%s」效果%s提供" % (
                _goal_zh(g), p.get("card_name") or p.get("card_id"),
                p.get("effect_id")))
        else:
            a = ch.get("assumption") or ""
            parts.append("需要%s（%s）" % (
                _goal_zh(g), _ASSUMP_ZH.get(a, a or ch.get("status"))))
    m = route.get("metrics") or {}
    res = []
    if m.get("hand_cards"):
        res.append("初始手牌需求%d张(%s)" % (
            len(m["hand_cards"]),
            ",".join(str(x) for x in m["hand_cards"])))
    for k, zh in (("normal_summons", "通常召唤"), ("special_summons", "特殊召唤"),
                  ("tributes", "祭品"), ("turns", "最少回合")):
        if int(m.get(k) or 0) > 1 or (k == "turns" and int(m.get(k) or 1) > 1):
            res.append("%s=%d" % (zh, int(m[k])))
    if m.get("opponent_deck_dep"):
        res.append("依赖对方卡组构成")
    if m.get("opponent_action"):
        res.append("依赖对方行动")
    if m.get("opponent_choice") or m.get("requires_opponent_field"):
        res.append("依赖对方自愿/场面")
    if route.get("approximations"):
        res.append("近似项:" + ",".join(route["approximations"]))
    if route.get("unverified_conditions"):
        res.append("未验证条件:%d项" % len(route["unverified_conditions"]))
    if route.get("unresolved"):
        res.append("未解决:" + ",".join(map(str, route["unresolved"])))
    parts.append("资源：" + ("；".join(res) if res else "无额外要求"))
    return "；".join(parts)


def _goal_zh(g):
    k = g.get("kind")
    if k in ("event", "event_any"):
        ev = g.get("event") or g.get("events")
        return "触发事件%s（执行者:%s）" % (ev, g.get("actor"))
    if k == "exists_card":
        loc = ",".join(str(x).replace("LOCATION_", "")
                       for x in g.get("locations") or ())
        return "存在卡牌 owner=%s loc=%s filter=%s" % (
            g.get("owner"), loc, g.get("filter") or "任意")
    if k == "self_location":
        return "该卡位于%s" % ",".join(
            str(x).replace("LOCATION_", "") for x in g.get("locations") or ())
    if k == "trap_ready":
        return "陷阱可发动（需先盖放）" if g.get("needs_prior_turn") else "陷阱当回合可发动"
    if k == "cost":
        return "支付代价%s" % g.get("cost")
    return str(k)
