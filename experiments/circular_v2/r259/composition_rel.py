"""Tactic effect extraction and A-L composition relation classifiers."""
from experiments.circular_v2.r251 import cards as C

ZONE_FROM = {"search": "DECK", "to_hand": "DECK", "send_to_grave": "DECK",
             "summon_deck": "DECK", "revive": "GRAVE", "discard": "HAND",
             "discard_effect": "HAND", "summon_from_hand": "HAND",
             "summon_self": "HAND", "normal_summon": "HAND",
             "special_summon_other": "DECK", "destroy": "FIELD",
             "banish": "FIELD", "to_deck": "FIELD"}
ZONE_TO = {"search": "HAND", "to_hand": "HAND", "send_to_grave": "GRAVE",
           "summon_deck": "FIELD", "revive": "FIELD", "discard": "GRAVE",
           "discard_effect": "GRAVE", "summon_from_hand": "FIELD",
           "summon_self": "FIELD", "normal_summon": "FIELD",
           "special_summon_other": "FIELD", "destroy": "GRAVE",
           "banish": "REMOVED", "to_deck": "DECK"}
EXTRA_OPS = ("xyz_summon", "link_summon", "synchro_summon", "fusion_summon",
             "contact_fusion")


def tactic_effect(t, index=None, locks=None):
    """Concrete pre/post resource effect record derived from a tactic T."""
    from . import tactic_model as TM
    plan = t.get("plan") or {}
    si = t.get("slots_info") or {}
    hand_need = set(int(c) for c in (plan.get("hand_init") or ()) or
                    (t.get("cards", {}).get("hand") or ()))
    extra_need = set(int(k) for k in (si.get("required_extra") or {}))
    produces, consumes, zone_need = [], [], []
    seen_p, seen_c, seen_z = set(), set(), set()

    def prod(op, cid, zone):
        if cid is None:
            return
        k = (op, int(cid), zone)
        if k not in seen_p:
            seen_p.add(k)
            produces.append({"op": op, "cid": int(cid), "zone": zone})

    def cons(cid, zone):
        if cid is None:
            return
        k = (int(cid), zone)
        if k not in seen_c:
            seen_c.add(k)
            consumes.append({"cid": int(cid), "zone": zone})

    def needz(cid, zone):
        if cid is None:
            return
        k = (int(cid), zone)
        if k not in seen_z:
            seen_z.add(k)
            zone_need.append({"cid": int(cid), "zone": zone})

    for mv in (t.get("O", {}).get("moves") or ()):
        op = str(mv.get("op"))
        tgt = mv.get("target")
        if op == "target" or tgt is None:
            continue
        tgt = int(tgt)
        frm = str(mv.get("from") or "").upper() or ZONE_FROM.get(op, "")
        if op in ("discard", "discard_effect"):
            cons(tgt, "HAND")
            prod(op, tgt, "GRAVE")
            continue
        if frm in ("DECK", "GRAVE", "HAND", "REMOVED", "FIELD"):
            needz(tgt, frm)
        if frm == "EXTRA" or (frm == "" and C.is_extra(tgt)):
            extra_need.add(tgt)
            needz(tgt, "EXTRA")
        dst = ZONE_TO.get(op)
        if dst:
            prod(op, tgt, dst)
        if frm == "FIELD" and op in ("destroy", "banish", "to_deck"):
            cons(tgt, "FIELD")
    for s in plan.get("steps") or ():
        op = str(s.get("op"))
        if op in EXTRA_OPS:
            for m in s.get("materials") or ():
                cons(int(m), "FIELD")
            tgt = s.get("target")
            if tgt is not None and op != "fusion_summon":
                prod(op, int(tgt), "FIELD")
                extra_need.add(int(tgt))
            if op == "fusion_summon":
                tgt = tgt if tgt is not None else s.get("card")
                if s.get("card"):
                    cons(int(s["card"]), "HAND")
        for cst in s.get("costs") or ():
            cid, z = cst.get("cid"), str(cst.get("zone") or "").upper()
            if cid is None:
                continue
            if z in ("HAND", "FIELD"):
                cons(int(cid), z)
            elif z:
                needz(int(cid), z)
        for d in s.get("discard") or ():
            if d:
                cons(int(d), "HAND")
                prod("discard", int(d), "GRAVE")
    deck_need = {z["cid"] for z in zone_need if z["zone"] == "DECK"}
    main_need = set(int(k) for k in (si.get("required_main") or {}))
    # listens: trigger-step condition events only
    events_l = set()
    if index is not None:
        for s in plan.get("steps") or ():
            if s.get("op") != "trigger":
                continue
            f = index.feat.get(int(s.get("card") or 0)) or {}
            for a in f.get("actions") or ():
                if a.get("eid") == s.get("effect"):
                    for e in a.get("events") or ():
                        events_l.add(TM.EVENT_LABEL.get(str(e), str(e).lower()))
                    for mv in a.get("moves") or ():
                        for e in {"search": ("SEARCHED", "TO_HAND"),
                                  "send_to_grave": ("TO_GRAVE",),
                                  "destroy": ("DESTROYED",),
                                  "banish": ("REMOVED",)}.get(
                                      str(mv.get("op")), ()):
                            events_l.add(TM.EVENT_LABEL.get(e, e.lower()))
    else:
        events_l = set(t.get("E", {}).get("listens") or ())
    events_p = set()
    for p in produces:
        for e in {"search": ("SEARCHED", "TO_HAND"),
                  "send_to_grave": ("TO_GRAVE",),
                  "discard": ("TO_GRAVE",), "destroy": ("DESTROYED",),
                  "banish": ("REMOVED",),
                  "summon_deck": ("SUMMON_SUCCESS", "SPSUMMON_SUCCESS"),
                  "revive": ("SUMMON_SUCCESS", "SPSUMMON_SUCCESS"),
                  "summon_from_hand": ("SUMMON_SUCCESS", "SPSUMMON_SUCCESS"),
                  "summon_self": ("SUMMON_SUCCESS", "SPSUMMON_SUCCESS"),
                  "normal_summon": ("SUMMON_SUCCESS",),
                  "set_szone": ("SSET",), "to_hand": ("TO_HAND",),
                  "draw": ("DRAW",)}.get(p["op"], ()):
            events_p.add(TM.EVENT_LABEL.get(e, e.lower()))
    generic = [s.get("filters") or [] for s in (si.get("H") or ())
               if s.get("k") == "match"]
    return {
        "id": t.get("id"), "starter": t.get("starter"),
        "evidence": t.get("evidence"), "title": t.get("title"),
        "hand_need": sorted(hand_need), "deck_need": sorted(deck_need),
        "main_need": sorted(main_need), "extra_need": sorted(extra_need),
        "zone_need": zone_need, "consumes": consumes, "produces": produces,
        "costs": list((t.get("C", {}).get("costs") or ())),
        "generic_hand": generic,
        "events_listen": events_l, "events_produce": events_p,
        "locks": list(locks or ()),
        "normal": sum(1 for s in plan.get("steps") or ()
                      if s.get("op") == "normal_summon"),
        "opponent": bool((t.get("P") or {}).get("opponent_play_required")),
        "payoffs": sorted(set(t.get("O", {}).get("payoffs") or ())),
        "named": sorted(set(int(c) for c in
                            (t.get("cards", {}).get("named") or ()))),
    }


from .composition_relations import (_filter_hit, _need_zones,  # noqa
                                     _produced_by_zone, relations)
