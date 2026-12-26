"""Generic terminal-capability classification from V2 actions and card text.

No card-name special cases. Tags are derived from text clauses, action ops,
costs, hopt keys and zone presence.
"""
import re

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2510 import forward_costs as FC
from experiments.circular_v2.r2510 import forward_rules as FR
from experiments.circular_v2.r2510 import state as ST

from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r25102 import hand_state as HS

IMPEDANCE_TAGS = ("removal:destroy", "removal:banish", "removal:send_grave",
                  "removal:bounce", "removal:release", "grave:banish",
                  "grave:send", "grave:bounce", "negate:effect",
                  "negate:activation", "negate:activation_destroy",
                  "negate:activation_banish")
OTHER_INTERFERENCE = ("hand:rip", "lock:continuous", "lock:resource_denial",
                      "lock:restriction")
OTHER_ABILITY = ("protect:target", "protect:destroy", "protect:effect",
                 "protect:replace", "value:followup", "value:next_turn",
                 "value:recycle", "value:draw", "value:burn", "value:win",
                 "value:battle_lethal")

_NUM = re.compile(r"(\d+)只")


def _num_targets(txt, act):
    m = _NUM.search(txt or "")
    if m:
        return int(m.group(1))
    if "尽可能" in (txt or "") or "全部" in (txt or ""):
        return "all"
    return 1


def _opp_facing(txt, act):
    if "对方" in (txt or ""):
        return True
    for grp in act.get("reqs") or ():
        for cl in grp:
            if (cl.get("owner") or "self") == "opponent":
                return True
    if act.get("kind") in ("quick", "trigger_quick") and (
            "对方" in (txt or "") or "那个效果" in (txt or "") or
            "那张卡" in (txt or "")):
        return True
    return False


def act_text(act):
    txt = act.get("text") or ""
    if act.get("tkind") or str(act.get("kind") or "").startswith("trigger"):
        from experiments.circular_v2.r25101 import formal_triggers as FT
        evs = tuple(sorted(set(act.get("events") or ())))
        return FT.trigger_clause(txt, evs)
    return txt


def classify_action(pool, cid, act):
    txt = act_text(act)
    ops = {m.get("op") for m in act.get("moves") or ()}
    tags = set()
    opp = _opp_facing(txt, act)
    is_pot = any(k in txt for k in ("不会被效果破坏", "不会被破坏", "不受",
                                     "不能作为效果的对象", "不会成为效果的对象",
                                     "代替", "不会被无效"))
    if "发动无效" in txt and not is_pot:
        tags.add("negate:activation")
        if "破坏" in txt:
            tags.add("negate:activation_destroy")
        if "除外" in txt:
            tags.add("negate:activation_banish")
    if "效果无效" in txt and "不会被无效" not in txt:
        tags.add("negate:effect")
    if "破坏" in txt and not any(p in txt for p in (
            "不会被效果破坏", "不会被破坏", "代替")):
        if opp or "场上的那张卡破坏" in txt:
            tags.add("removal:destroy")
    if "除外" in txt and not is_pot:
        if "墓地" in txt and opp:
            tags.add("grave:banish")
        elif opp:
            tags.add("removal:banish")
    if ("回到手卡" in txt or "回到持有者手卡" in txt) and opp:
        tags.add("removal:bounce")
    if ("回到卡组" in txt or "回到持有者卡组" in txt) and opp and "墓地" in txt:
        tags.add("grave:bounce")
    if ("送去墓地" in txt or "送去弃墓地" in txt) and opp and "墓地" in txt:
        tags.add("grave:send")
    if ("送去墓地" in txt or "解放" in txt) and opp and (
            "场上的" in txt or "对方场上" in txt):
        tags.add("removal:release" if "解放" in txt else "removal:send_grave")
    if "手卡" in txt and opp and any(k in txt for k in (
            "丢弃", "确认", "随机", "除外")):
        tags.add("hand:rip")
    if ("对方不能" in txt or "双方不能" in txt) and "不能" in txt:
        if "加入手卡" in txt or "抽卡" in txt or "发动" in txt:
            tags.add("lock:resource_denial")
        else:
            tags.add("lock:continuous")
    for lk in act.get("locks") or ():
        tags.add("lock:restriction")
    if ("不能作为效果的对象" in txt or "不会成为效果的对象" in txt or
            "不能把装备怪兽作为效果的对象" in txt):
        tags.add("protect:target")
    if "不会被效果破坏" in txt or "不会被破坏" in txt:
        tags.add("protect:destroy")
    if ("不受" in txt and "效果" in txt or "效果不会被无效化" in txt) and \
            not ("装备" in txt and ("只要" in txt or "只要有" in txt)):
        tags.add("protect:effect")
    if "代替" in txt and "破坏" in txt:
        tags.add("protect:replace")
    if ops & {"search", "to_hand"} and any(
            "DECK" in (m.get("from") or ()) for m in act.get("moves") or ()):
        tags.add("value:followup")
    if ops & {"revive", "summon_deck", "summon_self", "special_summon_other"}:
        tags.add("value:followup")
    if ("回到卡组" in txt or "加入手卡" in txt) and "墓地" in txt and not opp:
        tags.add("value:recycle")
        tags.add("value:next_turn")
    if "draw" in ops or "抽1张" in txt or "抽卡" in txt:
        tags.add("value:draw")
    if "给与对方" in txt and "伤害" in txt:
        tags.add("value:burn")
    if "决斗胜利" in txt:
        tags.add("value:win")
    return tags


def _timing(act, txt):
    if act.get("external") == "opponent_turn" or "对方回合" in (txt or ""):
        return "opponent_turn"
    if act.get("kind") in ("quick", "trigger_quick"):
        return "quick"
    if act.get("kind") == "trigger_optional" or act.get("tkind"):
        return "trigger"
    return "own_turn"


def _hopt_key(act):
    if int(act.get("hopt_n") or 99) <= 90:
        return "hopt:" + str(act.get("hopt") or "")
    return None


def _fusion_ok(st, pool, act, opts):
    from experiments.circular_v2.r2510 import extra as EX
    targets = EX.extra_targets_for_effect(pool, act)
    targets = [t for t in targets
               if (not opts.get("extra_pool") or t in opts["extra_pool"])
               and not EX.summon_blocked(t)]
    eav = opts.get("extra_avail")
    if eav is not None:
        targets = [t for t in targets
                   if int(eav.get(t, eav.get(str(t), 0))) >
                   int(st["extra_req"].get(t, 0))]
    for tgt in targets[:20]:
        if EX.combo_refs_for_fusion_effect(pool, st, act, tgt, cap=1):
            return True
    return False


def _costs_ok(st, pool, cid, act, src, opts):
    try:
        return bool(FC.cost_options(st, pool, cid, act, src, opts))
    except Exception:
        return False


def legal_moves(st, pool, opts):
    out = []
    for mv in HP.hand_expand(st, pool, opts):
        tag = mv[0]
        row = {"tag": tag, "legal_now": True}
        if tag == "action":
            cid, act, src = int(mv[1]), mv[2], mv[3]
            if not _costs_ok(st, pool, cid, act, src, opts):
                continue
            if act.get("fusion") and not _fusion_ok(st, pool, act, opts):
                continue
            row.update({"card": cid, "effect": act.get("eid"), "zone": src})
        elif tag == "trigger":
            row.update({"card": int(mv[2]), "effect": mv[3].get("eid"),
                        "zone": mv[4], "pending": True})
        elif tag == "skip_trigger":
            pend = st.get("pending") or []
            idx = mv[1]
            p = pend[idx] if 0 <= idx < len(pend) else {}
            row.update({"card": p.get("cid"), "effect": p.get("eid"),
                        "skip": True})
        elif tag == "normal":
            row.update({"card": int(mv[1])})
        elif tag == "extra":
            row.update({"kind": mv[1], "target": int(mv[2]),
                        "materials": [r.get("cid") for r in mv[3] or ()]})
        out.append(row)
    return out


def potential_effects(pool, st, opts):
    o = dict(opts)
    o["allow_external"] = True
    out = []
    pend_keys = set()
    for p in st.get("pending") or ():
        cid = int(p["cid"])
        pend_keys.add((cid, p.get("eid")))
        act = next((a for a in pool.actions(cid)
                    if a.get("eid") == p.get("eid")), None)
        if act is None:
            continue
        src = FR._src_zones(st, cid, act)
        if src:
            out.append((cid, act, src[0], "pending"))
    cards = set(st["hand"]) | set(st["field"]) | set(st["grave"]) |         set(st["banished"]) | set(st["szone"])
    for cid in sorted(cards):
        for act in pool.actions(cid):
            if (int(cid), act.get("eid")) in pend_keys:
                continue
            if act.get("tkind") == "unsupported_trigger":
                continue
            if "@" in str(act.get("eid") or ""):
                continue
            if not act.get("moves") and not act.get("fusion"):
                continue
            if "互相连接" in (act.get("text") or ""):
                continue
            if not FR._hopt_ok(st, act):
                continue
            if not FR.reqs_ok(st, pool, cid, act, o):
                continue
            srcs = FR._src_zones(st, cid, act)
            if not srcs:
                continue
            src = srcs[0]
            if not _costs_ok(st, pool, cid, act, src, o):
                continue
            if act.get("fusion") and not _fusion_ok(st, pool, act, o):
                continue
            if act.get("tkind") is not None or act.get("external"):
                status = "window_conditional"
            else:
                status = "legal_now"
            out.append((int(cid), act, src, status))
    return out


def _static_tags(txt):
    tags = set()
    if "不会被效果破坏" in txt or "不会被破坏" in txt:
        tags.add("protect:destroy")
    if ("不受" in txt and "效果" in txt or "效果不会被无效化" in txt) and \
            not ("装备" in txt and ("只要" in txt or "只要有" in txt)):
        tags.add("protect:effect")
    if "不能作为效果的对象" in txt or "不会成为效果的对象" in txt:
        tags.add("protect:target")
    if "代替" in txt and "破坏" in txt:
        tags.add("protect:replace")
    if "对方不能" in txt and "不能" in txt:
        tags.add("lock:continuous")
    return tags


def _equip_rows(pool, st):
    eqs = (st.get("flags") or {}).get("equips") or []
    rows = []
    for e in eqs:
        ec, tg = int(e.get("equip")), int(e.get("target"))
        f = pool.feat(ec)
        if "装备怪兽作为效果的对象" in (f.get("desc") or ""):
            rows.append({
                "cid": ec, "name": f["name"], "eid": "equip", "kind": "static",
                "zone": "SZONE", "timing": "static",
                "tags": ["protect:target"], "opponent_facing": True,
                "target_count": 1, "hopt": None, "legal_now": True,
                "status": "static", "requires_opponent_window": False,
                "unmodeled": [], "costs": [], "conditional": True,
                "protects_cid": tg})
    for cid, n in sorted(st["field"].items()):
        if int(n) <= 0:
            continue
        desc = pool.feat(int(cid)).get("desc") or ""
        if "不受" not in desc or "装备" not in desc:
            continue
        toks = re.findall(r"「([^」]+)」装备魔法卡", desc)
        if not toks:
            continue
        for e in eqs:
            nm = pool.feat(int(e.get("equip"))).get("name") or ""
            if any(t in nm for t in toks):
                rows.append({
                    "cid": int(cid), "name": pool.feat(int(cid))["name"],
                    "eid": "equip_static", "kind": "static", "zone": "MZONE",
                    "timing": "static", "tags": ["protect:effect"],
                    "opponent_facing": True, "target_count": 1, "hopt": None,
                    "legal_now": True, "status": "static",
                    "requires_opponent_window": False, "unmodeled": [],
                    "costs": [], "conditional": True})
                break
    return rows


def static_rows(pool, st):
    rows = []
    for zn, zone in (("field", "MZONE"), ("szone", "SZONE")):
        for cid in sorted(st[zn]):
            if int(st[zn].get(cid, 0)) <= 0:
                continue
            f = pool.feat(int(cid))
            tags = _static_tags(f.get("desc") or "")
            if not tags:
                continue
            rows.append({
                "cid": int(cid), "name": f["name"], "eid": "static",
                "kind": "static", "zone": zone, "timing": "static",
                "tags": sorted(tags), "opponent_facing": True,
                "target_count": 1, "hopt": None, "legal_now": True,
                "status": "static", "requires_opponent_window": False,
                "unmodeled": [], "costs": [], "conditional": True,
            })
    rows.extend(_equip_rows(pool, st))
    return rows


def _effect_row(pool, cid, act, src, legal_keys, st, opts, status=None):
    txt = act_text(act)
    tags = classify_action(pool, cid, act)
    opp = _opp_facing(txt, act)
    f = pool.feat(cid)
    lk = bool(legal_keys.get((int(cid), act.get("eid"))))
    row = {
        "cid": int(cid), "name": f["name"], "eid": act.get("eid"),
        "kind": act.get("kind"), "zone": src,
        "timing": _timing(act, txt), "tags": sorted(tags),
        "opponent_facing": bool(opp), "target_count": _num_targets(txt, act),
        "hopt": _hopt_key(act), "legal_now": lk,
        "status": status or ("legal_now" if lk else "conditional"),
        "requires_opponent_window": bool(
            opp or act.get("external") or act.get("tkind") == "event" or
            act.get("kind") in ("quick", "trigger_quick")),
        "unmodeled": list(act.get("unmodeled") or ()),
        "costs": [{"kind": c.get("kind"), "self": bool(c.get("self"))}
                  for c in act.get("costs") or ()],
        "capacity": _capacity(st, cid, act),
        "conditional": False,
    }
    return row


def _capacity(st, cid, act):
    """Max activations allowed by detach-style material costs; None if n/a."""
    caps = []
    for c in act.get("costs") or ():
        if c.get("kind") == "detach":
            mats = ((st.get("flags") or {}).get("xyz_mats") or {}).get(
                str(int(cid))) or []
            n = max(1, int(c.get("count") or 1))
            caps.append(len(mats) // n)
    return min(caps) if caps else None


def terminal_profile(pool, st, opts, include_potential=True):
    moves = legal_moves(st, pool, opts)
    legal_keys = {}
    for m in moves:
        if m.get("card") is not None and m.get("effect"):
            legal_keys[(int(m["card"]), m["effect"])] = True
    rows = []
    if include_potential:
        for cid, act, src, status in potential_effects(pool, st, opts):
            rows.append(_effect_row(pool, cid, act, src, legal_keys, st,
                                    opts, status=status))
        rows.extend(static_rows(pool, st))
    units, details = {}, {}
    legal_units, cond_units = {}, {}
    seen_units = set()
    tag_prefixes = ("removal:", "grave:", "negate:", "hand:", "lock:",
                    "protect:", "value:")
    for r in rows:
        for tag in r["tags"]:
            if not tag.startswith(tag_prefixes):
                continue
            key = r["hopt"] or "no-hopt:%d:%s" % (r["cid"], r["eid"])
            uk = (tag, key)
            if uk in seen_units:
                continue
            seen_units.add(uk)
            units[tag] = units.get(tag, 0) + 1
            if r.get("status") in ("legal_now", "pending"):
                legal_units[tag] = legal_units.get(tag, 0) + 1
            else:
                cond_units[tag] = cond_units.get(tag, 0) + 1
            details.setdefault(tag, []).append({
                "cid": r["cid"], "name": r["name"], "eid": r["eid"],
                "zone": r["zone"], "timing": r["timing"],
                "status": r.get("status"),
                "requires_opponent_window": r["requires_opponent_window"],
                "target_count": r["target_count"],
                "capacity": r.get("capacity"),
                "conditional": bool(r.get("conditional"))})
    comp = {}
    beh = {}
    for r in rows:
        comp.setdefault(r["cid"], []).append("%s:%s" % (r["eid"], r["zone"]))
        rel = [t for t in r["tags"] if t.startswith(tag_prefixes)]
        if not rel:
            continue
        key = r["hopt"] or "no-hopt:%d:%s" % (r["cid"], r["eid"])
        b = beh.setdefault(key, {
            "tags": set(), "statuses": set(), "cids": set(),
            "zones": set(), "timing": r["timing"],
            "requires_opponent_window": r["requires_opponent_window"]})
        b["tags"] |= set(rel)
        b["statuses"].add(r.get("status"))
        b["cids"].add(r["cid"])
        b["zones"].add(r["zone"])
    behavior = {"legal_now": 0, "conditional": 0, "static": 0,
                "shared_key_groups": [], "keys": {}}
    for key, b in sorted(beh.items()):
        sts = b["statuses"]
        if "legal_now" in sts or "pending" in sts:
            behavior["legal_now"] += 1
            kind = "legal_now"
        elif "static" in sts:
            behavior["static"] += 1
            kind = "static"
        else:
            behavior["conditional"] += 1
            kind = "conditional"
        rowb = {"kind": kind, "tags": sorted(b["tags"]),
                "cids": sorted(b["cids"]), "zones": sorted(b["zones"]),
                "timing": b["timing"],
                "requires_opponent_window": b["requires_opponent_window"]}
        behavior["keys"][key] = rowb
        if len(b["tags"]) > 1 or len(b["cids"]) > 1:
            behavior["shared_key_groups"].append({"key": key, **rowb})
    behavior["total"] = behavior["legal_now"] + behavior["conditional"] + \
        behavior["static"]
    competition = [
        {"cid": cid, "name": pool.feat(cid)["name"], "uses": sorted(set(u))}
        for cid, u in sorted(comp.items()) if len(set(u)) > 1]
    atk = sum(int(C.meta(c).get("atk") or 0) for c in st["field"])
    return {
        "zones": HS.zone_summary(st),
        "resources": HS.ledger(st),
        "legal_moves": moves,
        "effects": rows,
        "units": units,
        "legal_units": legal_units,
        "conditional_units": cond_units,
        "unit_details": details,
        "behavior_units": behavior,
        "competition": competition,
        "field_atk_sum": atk,
        "battle_lethal_vs_8000": bool(atk >= 8000),
        "timing_note": "units count distinct (tag, hopt/entity) behaviours; "
                       "legal_now/pending vs conditional separated",
    }


def state_capability_set(pool, st, opts):
    """Capability strings for F_T(s) comparisons (moves + potential tags)."""
    keys = set()
    for m in legal_moves(st, pool, opts):
        if m.get("tag") in ("action", "trigger"):
            keys.add("move:%s:%s:%s" % (m["tag"], m["card"], m.get("effect")))
        elif m.get("tag") == "normal":
            keys.add("move:normal:%s" % m["card"])
        elif m.get("tag") == "extra":
            keys.add("move:extra:%s:%s" % (m.get("kind"), m.get("target")))
    for cid, act, src, status in potential_effects(pool, st, opts):
        tags = classify_action(pool, cid, act)
        keys.add("pot:%d:%s:%s" % (cid, act.get("eid"), src))
        for t in tags:
            if t.startswith(("removal:", "grave:", "negate:", "hand:",
                             "lock:", "protect:", "value:")):
                keys.add("tag:%s:%s:%s" % (t, cid, act.get("eid")))
    return frozenset(keys)


_STATIC = {}
_STATIC_STATS = {"hits": 0, "misses": 0}

_ZONE_UP = {"hand": "HAND", "field": "MZONE", "grave": "GRAVE",
            "banished": "REMOVED", "szone": "SZONE"}


def static_card_caps(pool, cid):
    key = (id(pool.base) if hasattr(pool, "base") else id(pool), int(cid))
    if key in _STATIC:
        _STATIC_STATS["hits"] += 1
        return _STATIC[key]
    _STATIC_STATS["misses"] += 1
    out = []
    for act in pool.actions(int(cid)):
        if act.get("tkind") == "unsupported_trigger":
            continue
        if not act.get("moves") and not act.get("fusion"):
            continue
        if "互相连接" in (act.get("text") or ""):
            continue
        tags = sorted(classify_action(pool, int(cid), act))
        out.append({
            "eid": act.get("eid"), "kind": act.get("kind"),
            "tkind": act.get("tkind"), "zones": [str(z).upper()
                                                 for z in act.get("zones") or ()],
            "tags": tags, "hopt": _hopt_key(act),
            "hopt_n": int(act.get("hopt_n") or 99),
            "external": act.get("external"),
            "timing": _timing(act, act_text(act)),
            "opponent_facing": _opp_facing(act_text(act), act),
            "requires_window": bool(act.get("external") or
                                    act.get("tkind") == "event" or
                                    act.get("kind") in ("quick",
                                                        "trigger_quick")),
        })
    _STATIC[key] = out
    return out


def quick_capability_set(st, pool, opts):
    """Fast capability keys from zone presence (for large counterfactual sets)."""
    keys = set()
    for zname, up in _ZONE_UP.items():
        for cid in st[zname]:
            if int(st[zname][cid]) <= 0:
                continue
            for e in static_card_caps(pool, cid):
                if up not in e["zones"]:
                    continue
                if e["hopt"] and int(st["hopt"].get(e["hopt"].split(":", 1)[1],
                                                    0)) >= 1:
                    continue
                keys.add("pot:%d:%s:%s" % (int(cid), e["eid"], up))
                for t in e["tags"]:
                    keys.add("tag:%s:%d:%s" % (t, int(cid), e["eid"]))
            if zname == "hand" and pool.feat(int(cid)).get("normal_summonable"):
                keys.add("normal_card:%d" % int(cid))
                if not st["normal_used"]:
                    keys.add("normal:%d" % int(cid))
    return frozenset(keys)
