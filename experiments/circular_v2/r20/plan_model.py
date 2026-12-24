"""Parametric plan structures and label parsing helpers for R20."""
import hashlib
import json

LOC_NAMES = {1: "deck", 2: "hand", 4: "mzone", 8: "szone", 16: "grave",
             32: "banished", 64: "extra", 128: "overlay", 132: "field"}
CARD_PREFIXES = {"activate", "summon", "spsummon", "mset", "sset", "set",
                 "reposition", "attack"}
PROMPT_TO_TYPES = {
    "SELECT_IDLECMD": {"activate", "summon", "spsummon", "mset", "sset",
                       "set", "reposition", "to_bp", "to_ep", "to_m2",
                       "to_dp", "to_sp"},
    "SELECT_BATTLECMD": {"attack", "activate", "to_bp", "to_ep", "to_m2"},
    "SELECT_CHAIN": {"chain", "no_chain"},
    "SELECT_PLACE": {"place"},
    "SELECT_POSITION": {"position"},
    "SELECT_CARD": {"select"},
    "SELECT_SUM": {"select_sum"},
    "SELECT_UNSELECT_CARD": {"unselect_pick", "unselect", "finish", "select"},
    "SELECT_EFFECTYN": {"yes", "no"},
    "SELECT_YESNO": {"yes", "no"},
    "SELECT_OPTION": {"option"},
}


def loc_name(loc):
    try:
        return LOC_NAMES.get(int(loc), str(loc))
    except Exception:
        return str(loc)


def _parse_card_token(tok, player=None):
    body = tok
    if body.startswith("c"):
        body = body[1:]
    parts = body.split("@")
    try:
        code = int(parts[0])
    except Exception:
        return None
    p, loc, seq = player, None, None
    if len(parts) > 1:
        rest = parts[1]
        if rest.startswith("p") and ":" in rest:
            head, rest2 = rest.split(":", 1)
            try:
                p = int(head[1:])
            except Exception:
                pass
            bits = rest2.split(":")
        else:
            bits = rest.split(":")
        try:
            loc = int(bits[0])
            seq = int(bits[1]) if len(bits) > 1 else None
        except Exception:
            pass
    return {"code": code, "player": p, "loc": loc, "seq": seq}


def parse_label(label, player=None):
    """Parse an engine choice label into structured fields."""
    label = str(label or "")
    parts = label.split(":")
    pref = parts[0] if parts else ""
    out = {"raw": label, "prefix": pref, "cards": [], "effect": None,
           "desc": None, "place": None, "position": None, "value": None}
    if pref in ("select", "select_sum", "unselect_pick", "unselect"):
        rest = label.split(":", 1)[1] if ":" in label else ""
        if rest:
            for tok in rest.split(","):
                c = _parse_card_token(tok, player)
                if c:
                    out["cards"].append(c)
        return out
    if pref in CARD_PREFIXES:
        if len(parts) >= 2:
            c = _parse_card_token(parts[1], player)
            if c:
                out["cards"].append(c)
        if pref in ("activate", "reposition", "set") and len(parts) >= 5:
            out["effect"] = parts[4]
            if len(parts) >= 6:
                out["value"] = parts[5]
        if len(parts) >= 3 and out["cards"]:
            try:
                out["cards"][0]["loc"] = int(parts[2])
                out["cards"][0]["seq"] = int(parts[3]) if len(parts) > 3 else None
            except Exception:
                pass
        return out
    if pref == "chain":
        if len(parts) >= 4:
            c = _parse_card_token(parts[2], player)
            if c:
                out["cards"].append(c)
            out["desc"] = parts[3]
        if len(parts) >= 6 and out["cards"]:
            try:
                out["cards"][0]["loc"] = int(parts[4])
                out["cards"][0]["seq"] = int(parts[5])
            except Exception:
                pass
        return out
    if pref == "place" and len(parts) >= 2:
        bits = parts[1].split("/")
        try:
            out["place"] = {"player": int(bits[0]), "loc": int(bits[1]),
                            "seq": int(bits[2]) if len(bits) > 2 else None}
        except Exception:
            pass
        return out
    if pref == "position" and len(parts) >= 2:
        try:
            out["position"] = int(parts[1])
        except Exception:
            pass
        return out
    if pref in ("yes", "no", "option") and len(parts) >= 2:
        out["value"] = parts[1]
        return out
    return out


def parse_chain_desc(desc):
    try:
        return int(str(desc).lstrip("d"))
    except Exception:
        return None


def signature(obj):
    return hashlib.sha1(
        json.dumps(obj, sort_keys=True, ensure_ascii=False,
                   default=str).encode()).hexdigest()[:16]


def plan_sha(plan):
    return signature({"ops": plan.get("ops") or [],
                      "tactic_id": plan.get("tactic_id"),
                      "tier": plan.get("tier")})


def card_count_codes(cards):
    out = {}
    for c in cards or []:
        code = int(c.get("code", 0))
        out[code] = out.get(code, 0) + 1
    return out


def same_card_multiset(a, b):
    return card_count_codes(a) == card_count_codes(b)
