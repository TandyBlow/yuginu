"""Text and filter normalization helpers for R25.5 semantics."""
from experiments.circular_v2.r23 import effect_parse_api as EP
from experiments.circular_v2.r254 import profile as PR

ZMAP = {"mzone": "MZONE", "hand": "HAND", "grave": "GRAVE",
        "szone": "SZONE", "deck": "DECK", "extra": "EXTRA",
        "onfield": "MZONE", "removed": "REMOVED"}
SUMMON_EV = {"SUMMON_SUCCESS", "SPSUMMON_SUCCESS", "FLIP_SUMMON_SUCCESS"}
MOVE_TAGS = {"search": ["search"], "send_to_grave": ["grave_setup"],
             "destroy": ["removal"], "draw": ["draw"],
             "to_deck": ["recycle"], "set_szone": ["utility"]}


def _norm_ev(ev):
    ev = str(ev or "").upper()
    return ev[6:] if ev.startswith("EVENT_") else ev


def _upper(zones):
    return [ZMAP.get(str(z).lower(), str(z).upper()) for z in zones or ()]


def _clause(cid, eid):
    try:
        effs = EP.card_semantics(int(cid)).get("effects") or []
        for e in effs:
            if e.get("eid") == eid:
                desc = PR.profile(cid).get("desc") or ""
                return PR.R.effect_clause(desc, e.get("desc_idx")) or desc
    except Exception:
        pass
    return PR.profile(cid).get("desc") or ""


def _prefix(text):
    t = text or ""
    for sep in ("才能发动", "时发动", "场合发动", "的场合", "时才能"):
        if sep in t:
            t = t.split(sep)[0] + sep
            break
    return t


def _send_conditions(text):
    t = _prefix(text)
    out = {}
    if "这张卡" in t and "从卡组" in t and ("送去墓地" in t or "送墓" in t):
        out["from_zone"] = "DECK"
    elif "这张卡" in t and "从手卡" in t and ("送去墓地" in t or "送墓" in t):
        out["from_zone"] = "HAND"
    if "被效果送去墓地" in t or "被效果送去" in t or "被卡的效果送去墓地" in t:
        out["by_effect"] = True
    if "被对方" in t and ("送去墓地" in t or "送墓" in t):
        out["by_opponent"] = True
    if "以外的" in t and "召唤" in t and "特殊召唤" in t:
        out["other_same_setcode"] = True
    return out


def _cost_from_req(clause):
    ab = [str(x) for x in (clause.get("filter") or {}).get("abilities") or ()]
    zs = _upper(clause.get("zones"))
    for a, k in (("IsAbleToGraveAsCost", "send_to_grave"),
                 ("IsAbleToBanishAsCost", "banish"),
                 ("IsAbleToHandAsCost", "to_hand")):
        if a in ab:
            return {"kind": k, "zones": zs, "self": False,
                    "filter": clause.get("filter") or {},
                    "count": int(clause.get("min") or 1), "cost_like": True}
    return None


def _norm_move(m):
    op = m.get("op") or ""
    frm = _upper(m.get("from"))
    to = _upper([m.get("to")] if m.get("to") else [])
    rec = {"op": op, "from": frm, "to": to, "self": bool(m.get("self")),
           "filter": m.get("filter") or {}, "count": int(m.get("count") or 1),
           "targeting": bool(m.get("targeting"))}
    if op == "to_hand" and "DECK" in frm:
        rec["op"] = "search"
        rec["to"] = ["HAND"]
    if op == "search":
        rec["from"] = ["DECK"]
        rec["to"] = ["HAND"]
    if op == "special_summon":
        frm = frm or []
        if rec["self"]:
            rec["op"] = "summon_self"
        elif "DECK" in frm:
            rec["op"] = "summon_deck"
        elif "GRAVE" in frm:
            rec["op"] = "revive"
        elif "HAND" in frm:
            rec["op"] = "summon_from_hand"
        else:
            rec["op"] = "special_summon_other"
    if op == "send_to_grave" and not frm:
        rec["from"] = ["DECK"]
    if op == "discard" and "HAND" in frm:
        rec["op"] = "discard_effect"
        rec["from"] = ["HAND"]
    return rec


def _fill_filter(mv, supplies):
    flt = dict(mv.get("filter") or {})
    op = mv.get("op")
    kinds = {"search": ("search",), "send_to_grave": ("send_to_grave",),
             "summon_deck": ("summon",), "revive": ("revive", "summon"),
             "to_deck": ("recycle",), "destroy": ("destroy",),
             "set_szone": ("place_field", "set")}.get(op, ())
    for s in supplies:
        if s.get("kind") not in kinds:
            continue
        zs = _upper(s.get("zones"))
        if not set(zs) & set(mv.get("from") or (mv.get("to") or ())):
            continue
        sf = s.get("filter") or {}
        for k, v in sf.items():
            if v and not flt.get(k):
                flt[k] = v
    mv["filter"] = flt
    return mv


def _nflt(flt):
    return tuple(sorted((k, tuple(v) if isinstance(v, list) else v)
                        for k, v in (flt or {}).items() if v))


def _action_tags(moves):
    tags = []
    for m in moves:
        op = m["op"]
        if op == "summon_self":
            tags += ["special_summon", "field_body"]
        elif op == "summon_deck":
            tags += ["deck_summon", "special_summon", "field_body"]
        elif op == "revive":
            tags += ["revive", "special_summon"]
        elif op == "summon_from_hand":
            tags += ["special_summon", "field_body"]
        elif op in MOVE_TAGS:
            tags += MOVE_TAGS[op]
    seen = []
    for t in tags:
        if t not in seen:
            seen.append(t)
    return seen
