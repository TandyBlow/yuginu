"""Resource enumeration and restriction builders for counterfactuals."""
from experiments.circular_v2.r251 import cards as C

from experiments.circular_v2.r2510 import state as ST

from experiments.circular_v2.r25102 import capabilities as CAP
from experiments.circular_v2.r25102 import decks as DK


def _is_handtrap(pool, cid):
    for a in pool.actions(int(cid)):
        if a.get("kind") in ("quick", "trigger_quick") and \
                "HAND" in (a.get("zones") or ()) and (
                    a.get("external") or "对方回合" in (a.get("text") or "")):
            return True
    return False


def _is_light_fiend(cid):
    m = C.meta(int(cid))
    return C.is_monster(int(cid)) and int(m.get("attribute") or 0) == 16 \
        and int(m.get("race") or 0) == 8


def _restrict(rid, **kw):
    return {"rid": rid, **kw}


def enumerate_resources(pool, deck, hand, st, opts):
    """Return concrete resource items present in abstract state st."""
    out = []
    seen = set()

    def add(kind, label, restriction, cid=None, zone=None, eid=None,
            rid=None):
        rid = rid or ("%s:%s:%s:%s" % (kind, cid, zone, eid))
        if rid in seen:
            return
        seen.add(rid)
        out.append({"rid": rid, "kind": kind, "label": label, "cid": cid,
                    "zone": zone, "eid": eid, "restriction": restriction})

    if not st["normal_used"]:
        add("normal_summon", "一次通常召唤权", {"no_normal_summon": True},
            rid="normal")
    for cid in sorted(st["hand"]):
        if int(st["hand"].get(cid, 0)) <= 0:
            continue
        cid = int(cid)
        m = C.meta(cid)
        lab = DK.name_of(cid)
        if pool.feat(cid).get("hand_self_special"):
            add("self_special_hand", lab, {"forbid_use": [
                {"cid": cid, "zone": "hand"}]}, cid, "hand")
        if _is_light_fiend(cid):
            add("attr_hand", "光属性手牌:" + lab, {"forbid_use": [
                {"cid": cid, "zone": "hand"}]}, cid, "hand",
                rid="attr_hand:%d" % cid)
        if int(m.get("race") or 0) == 8:
            add("race_hand", "恶魔族手牌:" + lab, {"forbid_use": [
                {"cid": cid, "zone": "hand"}]}, cid, "hand",
                rid="race_hand:%d" % cid)
        sc = C.setcodes(cid)
        if 432 in sc:
            add("archetype_hand", "刻魔系列手牌:" + lab, {"forbid_use": [
                {"cid": cid, "zone": "hand"}]}, cid, "hand",
                rid="archetype_hand:%d" % cid)
        if _is_handtrap(pool, cid):
            add("handtrap", "可保留至对方回合的手坑:" + lab, {"forbid_use": [
                {"cid": cid, "zone": "hand"}]}, cid, "hand",
                rid="handtrap:%d" % cid)
        add("hand_card", "一张手牌:" + lab, {"forbid_use": [
            {"cid": cid, "zone": "hand"}]}, cid, "hand")
    for cid in sorted(st["grave"]):
        if int(st["grave"].get(cid, 0)) <= 0 or not C.is_monster(int(cid)):
            continue
        cid = int(cid)
        add("grave_monster", "墓地怪兽:" + DK.name_of(cid),
            {"forbid_use": [{"cid": cid, "zone": "grave"}]}, cid, "grave")
    grave_eff = 0
    for cid in sorted(st["grave"]):
        if int(st["grave"].get(cid, 0)) <= 0:
            continue
        for act in pool.actions(int(cid)):
            if "GRAVE" not in (act.get("zones") or ()) or not act.get("moves"):
                continue
            if not CAP.FR._hopt_ok(st, act):
                continue
            if grave_eff >= 3:
                break
            grave_eff += 1
            add("grave_effect", "墓地效果:%s:%s" % (
                DK.name_of(int(cid)), act.get("eid")),
                {"forbid_effects": {(int(cid), act.get("eid"))}},
                int(cid), "grave", act.get("eid"),
                rid="grave_effect:%d:%s" % (int(cid), act.get("eid")))
    # deck search targets available to present search effects
    search_flts = []
    present = set(st["hand"]) | set(st["field"]) | set(st["grave"]) | \
        set(st["szone"]) | set(st["banished"])
    for cid in sorted(present):
        for act in pool.actions(int(cid)):
            if not CAP.FR._hopt_ok(st, act):
                continue
            if "GRAVE" in (act.get("zones") or ()) and \
                    int(st["grave"].get(cid, 0)) <= 0:
                continue
            if "HAND" in (act.get("zones") or ()) and \
                    int(st["hand"].get(cid, 0)) <= 0:
                continue
            for m in act.get("moves") or ():
                if m.get("op") in ("search", "to_hand") and \
                        "DECK" in (m.get("from") or ()):
                    search_flts.append((m.get("filter") or {}))
    dav = opts.get("deck_avail") or {}
    used = st.get("deck_req") or {}
    targets = []
    for flt in search_flts:
        for c in pool.query(flt, zone="DECK"):
            c = int(c)
            if int(dav.get(c, 0)) > int(used.get(c, 0)) and c not in targets:
                targets.append(c)
                break
    for cid in targets[:3]:
        add("deck_target", "卡组检索目标:" + DK.name_of(cid),
            {"forbid_deck_cids": [cid]}, cid, "deck",
            rid="deck_target:%d" % cid)
    if sum(int(v) for v in st["field"].values()) < 6:
        add("monster_zone", "一个可用怪兽区域", {"field_cap": 5},
            rid="monster_zone")
    add("emz", "一个额外怪兽区", {"no_emz": True}, rid="emz")
    eav = opts.get("extra_avail") or {}
    ereq = st.get("extra_req") or {}
    epool = list(opts.get("extra_pool") or [])
    for cid in sorted(eav):
        if int(eav.get(cid, 0)) <= int(ereq.get(int(cid), 0)):
            continue
        if len([x for x in out if x["kind"] == "extra_card"]) >= 3:
            continue
        new_pool = [c for c in epool if int(c) != int(cid)]
        add("extra_card", "额外卡组怪兽:" + DK.name_of(int(cid)),
            {"extra_pool": new_pool}, int(cid), "extra",
            rid="extra_card:%d" % int(cid))
    hopt_seen = 0
    o = dict(opts)
    o["allow_external"] = True
    for cid, act, src, status in CAP.potential_effects(pool, st, opts):
        hk = CAP._hopt_key(act)
        if not hk or hopt_seen >= 4:
            continue
        if int(st["hopt"].get(str(act.get("hopt") or ""), 0)) >= 1:
            continue
        hopt_seen += 1
        add("unused_hopt", "未使用同名效果:%s:%s" % (
            DK.name_of(cid), act.get("eid")),
            {"forbid_effects": {(int(cid), act.get("eid"))}},
            int(cid), src, act.get("eid"),
            rid="unused_hopt:%d:%s" % (int(cid), act.get("eid")))
    if st.get("pending"):
        for p in st["pending"]:
            if not p.get("forced"):
                add("pending_event", "待处理事件触发:%s:%s" % (
                    DK.name_of(int(p["cid"])), p.get("eid")),
                    {"forbid_effects": {(int(p["cid"]), p.get("eid"))}},
                    int(p["cid"]), "pending", p.get("eid"),
                    rid="pending_event:%s:%s" % (p["cid"], p.get("eid")))
    return out


def merge_restrictions(items):
    o = {}
    fu = []
    fe = set()
    for it in items:
        r = it.get("restriction") or {}
        for k, v in r.items():
            if k == "forbid_use":
                fu.extend(v)
            elif k == "forbid_effects":
                fe |= set(v)
            elif k == "extra_pool":
                if "extra_pool" in o:
                    o["extra_pool"] = [c for c in o["extra_pool"]
                                       if c in set(v)]
                else:
                    o["extra_pool"] = list(v)
            elif k == "forbid_deck_cids":
                o[k] = sorted(set(o.get(k) or []) | set(v))
            elif k == "forbid_extra_cids":
                o[k] = sorted(set(o.get(k) or []) | set(v))
            elif k == "field_cap":
                o[k] = min(int(o.get(k, 6)), int(v))
            else:
                o[k] = v
    if fu:
        o["forbid_use"] = fu
    if fe:
        o["forbid_effects"] = fe
    return o


def uses_resource(route, res):
    cid, eid, kind, zone = res.get("cid"), res.get("eid"), res["kind"], \
        res.get("zone")
    for s in route.get("steps") or ():
        op = s.get("op")
        if kind == "normal_summon" and op == "normal_summon":
            return True
        if kind == "monster_zone" and (op == "normal_summon" or
                                       str(op).endswith("_summon")):
            return True
        if kind == "emz" and str(op).endswith("_summon"):
            return True
        cids = set()
        for k in ("card", "target"):
            if s.get(k) is not None:
                cids.add(int(s[k]))
        for k in ("search", "discard", "targets", "materials"):
            for c in s.get(k) or ():
                if c is not None:
                    cids.add(int(c))
        for c in s.get("costs") or ():
            if c.get("cid") is not None:
                cids.add(int(c["cid"]))
        if cid is not None and int(cid) in cids:
            if kind == "grave_effect" or kind == "unused_hopt":
                if s.get("card") == cid and s.get("effect") == eid:
                    return True
                continue
            return True
        if kind == "deck_target" and cid in (s.get("search") or ()):
            return True
    return False
