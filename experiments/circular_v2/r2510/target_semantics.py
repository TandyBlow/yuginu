"""Program-generated target semantics and full-pool related scan (P1)."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import procedures as PR

from . import extra as EX, pool as PL, providers as PV, semantics as SM


def _act_view(pool, a):
    moves = []
    for m in a.get("moves") or ():
        moves.append({"op": m.get("op"), "from": m.get("from"),
                      "to": m.get("to"), "self": bool(m.get("self")),
                      "filter_desc": SM.describe_filter(m.get("filter") or {}),
                      "count": m.get("count", 1)})
    fus = a.get("fusion")
    if fus:
        tgts = EX.extra_targets_for_effect(pool, a)
        fus = dict(fus)
        fus["legal_targets"] = tgts
        fus["legal_target_names"] = [SM.brief(t)["name"] for t in tgts]
    return {
        "eid": a.get("eid"), "zones": a.get("zones"),
        "tkind": a.get("tkind"), "hopt_n": a.get("hopt_n"),
        "hopt": a.get("hopt"), "text": a.get("text"),
        "reqs": [[{"owner": cl.get("owner"), "zones": cl.get("zones"),
                   "filter_desc": SM.describe_filter(cl.get("filter") or {}),
                   "min": cl.get("min", 1)} for cl in grp]
                 for grp in (a.get("reqs") or ())],
        "costs": [{"kind": c.get("kind"), "zones": c.get("zones"),
                   "self": bool(c.get("self")),
                   "filter_desc": SM.describe_filter(c.get("filter") or {})}
                  for c in (a.get("costs") or ())],
        "moves": moves,
        "or_moves": a.get("or_moves"),
        "fusion": fus, "locks": a.get("locks"),
        "external": bool(a.get("external")),
        "events": a.get("events"),
    }


def scan_search_targets(pool, target):
    acts = pool.actions(int(target))
    e1 = next((a for a in acts if a.get("eid") == "e1"), None)
    flt = {}
    for m in (e1 or {}).get("moves") or ():
        if m.get("op") == "search":
            flt = m.get("filter") or {}
            break
    cids = pool.query(flt, zone="DECK")
    rows = []
    for cid in cids:
        f = pool.feat(cid)
        disc_trig = any(
            "TO_GRAVE" in (a.get("events") or ()) and
            "丢弃" in (a.get("text") or "")
            for a in f["actions"])
        rows.append({
            "cid": int(cid), "name": f["name"],
            "attr": f["attr"], "race": f["race"], "level": f["level"],
            "setcodes": f["setcodes"], "normal_summonable":
                bool(f["normal_summonable"]),
            "hand_self_special": bool(f["hand_self_special"]),
            "hand_actions": len(f["hand_actions"]),
            "gy_actions": len(f["gy_actions"]),
            "field_actions": len(f["field_actions"]),
            "discard_trigger": disc_trig,
            "usable_in_hand": bool(f["hand_actions"] or f["normal_summonable"]
                                   or f["hand_self_special"]),
            "usable_in_gy": bool(f["gy_actions"] or disc_trig),
            "text": f["desc"],
        })
    return {"filter": flt, "n": len(rows), "rows": rows}


def scan_full_pool(pool, target, demands):
    gy_cards, discard_triggers, searchers = [], [], []
    tgtsc = set(C.setcodes(int(target)))
    tgt_name = C.name(int(target))
    for cid in pool.main:
        f = pool.feat(cid)
        if f["gy_actions"]:
            gy_cards.append(int(cid))
        if any("TO_GRAVE" in (a.get("events") or ()) and
               "丢弃" in (a.get("text") or "") for a in f["actions"]):
            discard_triggers.append(int(cid))
        for a in f["actions"]:
            for m in a.get("moves") or ():
                if m.get("op") not in ("search", "to_hand") or \
                        "DECK" not in (m.get("from") or ()):
                    continue
                flt = m.get("filter") or {}
                if pool.matches(int(target), flt) or (
                        tgtsc and set(flt.get("setcards") or ()) & tgtsc):
                    searchers.append({"cid": int(cid), "name": f["name"],
                                      "filter_desc":
                                          SM.describe_filter(flt)})
                    break
    extra_users = []
    for cid in pool.extra:
        spec = PR.procedure(cid)
        desc = C.meta(cid).get("desc") or ""
        req = EX._desc_link_req(cid) or spec.get("filter") or {}
        uses_light_fiend = bool(
            EX.parse_link_desc(cid) or "光属性" in desc or "恶魔族" in desc or
            "LIGHT" in str(req) or req.get("attr_groups") or
            req.get("race_groups"))
        if uses_light_fiend:
            extra_users.append({"cid": int(cid), "name": C.name(cid),
                                "kind": spec.get("kind")})
    summary = {
        "n_main": len(pool.main), "n_extra": len(pool.extra),
        "n_cards_with_gy_actions": len(gy_cards),
        "n_discard_triggers": len(discard_triggers),
        "n_searchers_of_target": len(searchers),
        "n_extra_monsters_mentioning_light_fiend": len(extra_users),
        "top_gy_cards": [{"cid": c, "name": C.name(c),
                          "n": len(pool.feat(c)["gy_actions"])}
                         for c in sorted(
                             gy_cards, key=lambda x: -len(
                                 pool.feat(x)["gy_actions"]))[:20]],
        "top_discard_triggers": [{"cid": c, "name": C.name(c)}
                                 for c in discard_triggers[:20]],
    }
    return {"summary": summary, "gy_cards": gy_cards,
            "discard_triggers": discard_triggers,
            "searchers_of_target": searchers,
            "extra_candidates": extra_users[:120],
            "demand_summary": PV.summarize_demands(demands)}


def build_target_semantics(pool, target):
    cid = int(target)
    meta = C.meta(cid)
    acts = pool.actions(cid)
    demands = PV.derive_demands(pool, cid, max_depth=2, expand_limit=6,
                                node_cap=90)
    scan = scan_search_targets(pool, cid)
    full = scan_full_pool(pool, cid, demands)
    e1 = next((a for a in acts if a.get("eid") == "e1"), {})
    e2 = next((a for a in acts if a.get("eid") == "e2"), {})
    fus = e2.get("fusion") or {}
    extras = EX.extra_targets_for_effect(pool, e2) if fus else []
    relations = {
        "e1_then_e2_same_duel": {
            "e1_zone_flow": "HAND->SZONE->GRAVE",
            "e2_zone": "GRAVE (banish_self cost)",
            "e1_discard_order": "search from DECK to HAND, then discard_effect",
            "can_discard_just_searched": True,
            "evidence": "engine full-pool scan: discard_self_ok rows",
        },
        "hopt_groups": {"e1": e1.get("hopt"), "e2": e2.get("hopt")},
        "self_lock": e1.get("locks") or e2.get("locks") or [],
        "search_filter_desc": scan["filter"],
        "extra_fusion_filter": fus.get("target_filter"),
        "extra_fusion_targets": [
            {"cid": int(t), "name": SM.brief(t)["name"],
             "desc": C.meta(t).get("desc")} for t in extras],
    }
    return {
        "target": cid, "name": C.name(cid), "desc": meta.get("desc"),
        "type": meta.get("type"), "attr": meta.get("attribute"),
        "race": meta.get("race"), "setcodes": C.setcodes(cid),
        "raw_script_path": "script/c%d.lua" % cid,
        "actions": [_act_view(pool, a) for a in acts],
        "relations": relations,
        "legal_search_targets": scan,
        "full_pool_scan": full,
        "demands": demands,
    }
