"""Generic raw-Lua static baseline (regex over script.zip) for R12 comparison."""
import json
import re
import time
import zipfile
from pathlib import Path

from . import common
from .raw_lua_util import _tokens, _kind, all_scripts, SCRIPT_ZIP

_FN = re.compile(r"function\s+(\w+)\.(\w+)\s*\(([^)]*)\)(.*?)(?=\nfunction |\Z)",
                 re.S)
_OBJ = re.compile(r"local\s+(\w+)\s*=\s*(?:Effect\.CreateEffect\(c\)|"
                  r"(\w+):Clone\(\))")
_ATTR = re.compile(r"\b(\w+):(SetType|SetCode|SetProperty|SetRange|"
                   r"SetCategory|SetCountLimit|SetCondition|SetCost|SetTarget|"
                   r"SetOperation|SetTargetRange)\(([^\n]*)\)")
_OP_RULES = [
    ("NegateSummon", "capability", "negate_summon"),
    ("NegateActivation", "capability", "negate_activation"),
    ("NegateEffect", "capability", "negate_effect"),
    ("SpecialSummon", "op", "special_summon"),
    ("Destroy", "op", "destroy"),
    ("GetControl", "op", "control_change"),
    ("SwapControl", "op", "control_change"),
    ("ChangeControl", "op", "control_change"),
    ("SendtoHand", "op", "to_hand"),
    ("SendtoDeck", "op", "to_deck"),
    ("SendtoGrave", "op", "send_to_grave"),
    ("Remove", "op", "banish"),
    ("Release", "op", "release"),
    ("Draw", "op", "draw"),
    ("SearchDeck", "op", "search"),
    ("MoveToField", "op", "place_field"),
    ("SSet", "op", "set_szone"),
    ("ChangePosition", "op", "change_position"),
]
_COST_RULES = [("PayLPCost", "lp"), ("SendtoGrave", "send_grave"),
               ("Release", "release"), ("DiscardHand", "discard"),
               ("Remove", "banish"), ("Detach", "detach"),
               ("ChangePosition", "change_position")]
_CAP_CODES = {"EFFECT_TRAP_ACT_IN_SET_TURN": "trap_same_turn"}
_OP_EVENT = {"NegateSummon": "EVENT_SUMMON_NEGATED",
             "NegateActivation": "EVENT_CHAIN_NEGATED",
             "NegateEffect": "EVENT_CHAIN_NEGATED",
             "SpecialSummon": "EVENT_SPSUMMON"}


def parse_script(cid, text):
    funcs = {m.group(2): m.group(4) for m in _FN.finditer(text)}
    pairs, cur = [], None
    for line in text.splitlines():
        mo = _OBJ.search(line)
        if mo:
            name, clone = mo.group(1), mo.group(2)
            if clone and cur:
                attrs = dict(cur[1])
            else:
                attrs = {k: [] for k in ("type", "code", "property",
                                         "range", "category")}
            cur = (name, attrs)
            pairs.append(cur)
            continue
        if cur is None:
            continue
        ma = _ATTR.search(line)
        if not ma:
            continue
        key, val = ma.group(2), ma.group(3)
        if key in ("SetCondition", "SetCost", "SetTarget", "SetOperation"):
            cur[1][key[3:].lower()] = val.strip()
        elif key in ("SetCountLimit", "SetTargetRange"):
            cur[1][key] = val.strip()
        else:
            k = {"SetType": "type", "SetCode": "code",
                 "SetProperty": "property", "SetRange": "range",
                 "SetCategory": "category"}.get(key)
            if k:
                cur[1][k] = _tokens(val)
    out = []
    for name, a in pairs:
        eff = {"effect_id": name, "span": f"raw:{name}",
               "kind": _kind(a.get("type", [])), "mandatory": None,
               "event_codes": list(a.get("code", [])),
               "special_codes": [], "raw_type": a.get("type", []),
               "raw_property": a.get("property", []),
               "raw_range": a.get("range", []),
               "raw_count": a.get("SetCountLimit"),
               "requirements": [], "provisions": [], "handlers": {}}
        for role in ("condition", "cost", "target", "operation"):
            fn = a.get(role)
            if fn:
                m = re.search(r"\.(\w+)\s*$", fn.strip().rstrip(")"))
                eff["handlers"][role] = funcs.get(m.group(1), "") if m else ""
        _raw_atoms(eff)
        out.append(eff)
    return out


def _raw_atoms(eff):
    h = eff["handlers"]
    cond = h.get("condition") or ""
    actor = "opponent" if "rp==1-tp" in cond else (
        "self" if "rp==tp" in cond else "any")
    for code in eff.get("event_codes") or ():
        if code.startswith("EVENT_"):
            eff["requirements"].append({"kind": "event", "event": code,
                                        "actor": actor, "span": eff["span"],
                                        "rule": "raw:SetCode"})
    if "Duel.IsExistingMatchingCard" in cond:
        eff["requirements"].append({"kind": "exists_card", "owner": "any",
                                    "locations": [], "filter": {},
                                    "span": eff["span"], "rule": "raw:cond"})
    if "IsLocation" in cond and "LOCATION_" in cond:
        locs = [t for t in _tokens(cond) if t.startswith("LOCATION_")]
        eff["requirements"].append({"kind": "self_location", "locations": locs,
                                    "span": eff["span"], "rule": "raw:cond"})
    cost = h.get("cost") or ""
    seen_c = set()
    for needle, name in _COST_RULES:
        if needle in cost and name not in seen_c:
            seen_c.add(name)
            eff["requirements"].append({"kind": "cost", "cost": name,
                                        "span": eff["span"], "rule": "raw:cost"})
    body = h.get("operation") or ""
    for needle, kind, name in _OP_RULES:
        if needle not in body:
            continue
        if kind == "capability":
            eff["provisions"].append({"kind": "capability", "name": name,
                                      "span": eff["span"], "rule": "raw:op"})
            ev = _OP_EVENT.get(needle)
            if ev:
                eff["provisions"].append({"kind": "event", "event": ev,
                                          "actor": actor, "span": eff["span"],
                                          "rule": "raw:op"})
        else:
            eff["provisions"].append({"kind": "op", "op": name,
                                      "controller": "self",
                                      "target": {"filter": {}, "locations": []},
                                      "span": eff["span"], "rule": "raw:op"})
    for tok in _tokens(" ".join(eff.get("raw_type", [])) + " " +
                       " ".join(eff.get("raw_property", [])) + " " +
                       " ".join(eff.get("event_codes", []))):
        if tok in _CAP_CODES:
            eff["provisions"].append({"kind": "capability",
                                      "name": _CAP_CODES[tok],
                                      "span": eff["span"], "rule": "raw:SetCode"})
    seenp, uniq = set(), []
    for p in eff["provisions"]:
        k = (p.get("kind"), p.get("name"), p.get("op"), p.get("event"))
        if k not in seenp:
            seenp.add(k)
            uniq.append(p)
    eff["provisions"] = uniq


def build_index(out_path=None):
    from .index_build import connect_index
    out_path = Path(out_path or (common.CACHE / "index_raw.sqlite3"))
    idx = connect_index(out_path)
    idx.executescript("delete from card; delete from provision;"
                      "delete from requirement;")
    t0 = time.perf_counter()
    cards = effects = nprov = nreq = 0
    for cid, text in all_scripts():
        effs = parse_script(cid, text)
        card = {"card_id": cid, "meta": common.card_meta(cid),
                "v2_status": "raw_lua", "effects": effs, "unresolved": [],
                "missing_v2": False}
        idx.execute("insert or replace into card values(?,?,?,?)",
                    (cid, "", "raw_lua", json.dumps(card, ensure_ascii=False)))
        cards += 1
        effects += len(effs)
        for e in effs:
            for r in e["requirements"]:
                nreq += 1
                idx.execute("insert into requirement values(?,?,?,?,?,?)",
                            (cid, e["effect_id"], r["kind"],
                             r.get("event") or r.get("cost") or r["kind"],
                             "requirement", json.dumps(r, ensure_ascii=False)))
            for p in e["provisions"]:
                nprov += 1
                idx.execute("insert into provision values(?,?,?,?,?,?)",
                            (cid, e["effect_id"], p["kind"],
                             p.get("name") or p.get("op") or p.get("event"),
                             "provision", json.dumps(p, ensure_ascii=False)))
    idx.commit()
    idx.close()
    return {"cards": cards, "effects": effects, "provisions": nprov,
            "requirements": nreq, "db": str(out_path),
            "elapsed_sec": round(time.perf_counter() - t0, 3)}
