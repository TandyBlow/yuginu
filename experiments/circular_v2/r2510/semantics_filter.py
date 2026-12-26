"""Filter compaction, matching and descriptions."""
import json

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filters as F


_FILTER_KEYS = ("type_groups", "race_groups", "attr_groups", "setcards",
                "codes", "not_codes", "negated", "level_min", "level_max",
                "level_eq", "rank_min", "rank_max", "rank_eq", "link_min",
                "link_max", "link_eq", "attack_min", "attack_max",
                "defense_min", "defense_max", "tuner", "faceup", "wrapped",
                "abilities", "or_groups", "unmodeled")


def compact_filter(flt):
    if not flt:
        return {}
    out = {}
    for k in _FILTER_KEYS:
        v = flt.get(k)
        if v in (None, [], {}, False):
            continue
        out[k] = v
    return out


def compact_action(a):
    reqs = []
    for grp in a.get("reqs") or ():
        items = []
        for cl in grp:
            items.append({"owner": cl.get("owner") or "self",
                          "zones": list(cl.get("zones") or ()),
                          "filter": compact_filter(cl.get("filter")),
                          "min": int(cl.get("min") or 1)})
        reqs.append(items)
    costs, seen = [], set()
    for c in a.get("costs") or ():
        k, zs, sf = c.get("kind"), tuple(sorted(c.get("zones") or ())), \
            bool(c.get("self"))
        if k == "send_to_grave" and sf and zs == ("HAND",):
            k = "send_self_to_grave"
        sig = (k, zs, sf, json.dumps(c.get("filter") or {}, sort_keys=True))
        if sig in seen:
            continue
        seen.add(sig)
        costs.append({"kind": k, "zones": list(c.get("zones") or ()),
                      "self": sf, "filter": compact_filter(c.get("filter")),
                      "count": int(c.get("count") or 1)})
    moves = [{"op": m.get("op"), "from": list(m.get("from") or ()),
              "to": list(m.get("to") or ()), "self": bool(m.get("self")),
              "filter": compact_filter(m.get("filter")),
              "count": int(m.get("count") or 1)} for m in a.get("moves") or ()]
    out = {
        "eid": a.get("eid"), "kind": a.get("kind"),
        "zones": list(a.get("zones") or ()), "tkind": a.get("tkind"),
        "events": list(a.get("events") or ()),
        "external": a.get("external"), "self_trigger": bool(a.get("self_trigger")),
        "field_event": bool(a.get("field_event")), "costs": costs,
        "reqs": reqs, "moves": moves, "hopt": a.get("hopt"),
        "hopt_n": int(a.get("hopt_n") or 99),
        "unmodeled": list(a.get("unmodeled") or ()),
        "text": a.get("text") or "",
    }
    for k in ("fusion", "or_moves", "locks", "field_only"):
        if a.get(k):
            out[k] = a[k]
    return out


def filter_match(cid, flt):
    flt = flt or {}
    typ = C.type_bits(int(cid))
    if any(flt.get(k) is not None for k in ("level_min", "level_max",
                                            "level_eq")) and \
            (typ & (0x4000000 | 0x800000)):
        return False
    if any(flt.get(k) is not None for k in ("rank_min", "rank_max",
                                            "rank_eq")) and \
            not (typ & 0x800000):
        return False
    try:
        return F.match(C.meta(int(cid)), flt)
    except Exception:
        return False


def describe_filter(flt):
    if not flt:
        return "任意卡"
    parts = []
    names = {"RACE_FIEND": "恶魔族", "ATTRIBUTE_LIGHT": "光属性",
             "TYPE_MONSTER": "怪兽", "TYPE_FUSION": "融合",
             "TYPE_SPELL": "魔法", "TYPE_TRAP": "陷阱",
             "TYPE_EFFECT": "效果", "TYPE_LINK": "连接",
             "TYPE_SYNCHRO": "同调", "TYPE_XYZ": "超量"}
    for g in flt.get("type_groups") or ():
        parts.append("+".join(names.get(x, x) for x in
                              (g.get("names") or [f"type:0x{g.get('mask',0):x}"])))
    for g in flt.get("race_groups") or ():
        parts.append("|".join(names.get(x, x) for x in
                              (g.get("names") or [f"race:{g.get('bits',0)}"])))
    for g in flt.get("attr_groups") or ():
        parts.append("|".join(names.get(x, x) for x in
                              (g.get("names") or [f"attr:{g.get('bits',0)}"])))
    for s in flt.get("setcards") or ():
        parts.append(f"系列0x{s:x}")
    for c in flt.get("codes") or ():
        parts.append(f"卡名{c}")
    for c in flt.get("not_codes") or ():
        parts.append(f"非{c}")
    for k, lab in (("level_min", "等级>="), ("level_max", "等级<="),
                   ("level_eq", "等级="), ("rank_eq", "阶级="),
                   ("link_eq", "连接="), ("attack_min", "攻击>="),
                   ("defense_min", "守备>=")):
        if flt.get(k) is not None:
            parts.append(f"{lab}{flt[k]}")
    if flt.get("tuner") is True:
        parts.append("调整")
    if flt.get("wrapped") == "nontuner":
        parts.append("非调整")
    return " ".join(parts) or F.describe(flt) or "任意卡"


def action_tag(a):
    ops = []
    for m in a.get("moves") or ():
        ops.append(m["op"])
    if a.get("fusion"):
        ops.append("fusion")
    return ",".join(ops) or "-"


def brief(cid):
    m = C.meta(int(cid))
    return {"cid": int(cid), "name": m.get("name") or str(cid),
            "desc": (m.get("desc") or "").replace("\r\n", " / "),
            "type": int(m.get("type") or 0), "attr": int(m.get("attribute") or 0),
            "race": int(m.get("race") or 0), "level": C.level(int(cid)),
            "setcodes": C.setcodes(int(cid)), "extra": bool(C.is_extra(int(cid)))}


