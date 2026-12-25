"""R25.7 event vocabulary over real-engine event traces.

Empirical mapping (verified in cases_d6 real-engine runs):
  chain_negated  -> negate_activation (e.g. 天罚, 神之宣告 negating an activation)
  chain_disabled -> negate_effect     (e.g. 灰流丽 negating an effect)
  summon/ssummon negation emits no chain_* event; it shows up as
  `summoning`/`spsummoning` without the matching `summoned`/`spsummoned` and a
  move of the summoning card from the monster zone to grave/banished.
"""

EVENT_TYPES = (
    "activate", "resolve", "negate_activation", "negate_effect", "chain_end",
    "summon_attempt", "summon", "special_summon_attempt", "special_summon",
    "move", "destroy", "send_grave", "banish", "return_hand", "return_deck",
    "return_extra", "draw", "pay_lp", "damage", "recover", "lp_update",
    "attack_declared", "battle", "win", "set", "position_change",
    "attack_disabled", "field_disabled", "new_turn", "new_phase",
)

LOC_DECK, LOC_HAND, LOC_MZONE, LOC_SZONE = 1, 2, 4, 8
LOC_GRAVE, LOC_REMOVED, LOC_EXTRA = 16, 32, 64
REASON_DESTROY = 0x1
REASON_BATTLE = 0x20
REASON_MATERIAL = 0x8


def _loc(info):
    return int((info or {}).get("location") or 0)


def classify_move(e):
    frm, to = _loc(e.get("from")), _loc(e.get("to"))
    reason = int(e.get("reason") or 0)
    if to == LOC_GRAVE:
        return "destroy" if reason & REASON_DESTROY else "send_grave"
    if to == LOC_REMOVED:
        return "banish"
    if to == LOC_HAND:
        return "return_hand"
    if to == LOC_DECK:
        return "return_deck"
    if to == LOC_EXTRA:
        return "return_extra"
    if to in (LOC_MZONE, LOC_SZONE):
        return "summon" if frm != LOC_SZONE else "set"
    return "move"


def normalize(raw_events):
    """Map raw parse_events dicts to the r257 event vocabulary."""
    out = []
    for e in raw_events or ():
        k = e.get("kind")
        item = {"raw": k, "actor": e.get("controller"), "code": e.get("code"),
                "desc_code": e.get("desc_code"),
                "desc_index": e.get("desc_index"),
                "from": e.get("from"), "to": e.get("to"),
                "reason": e.get("reason"), "amount": None,
                "player": e.get("player")}
        if k == "chain_activate":
            item["type"] = "activate"
        elif k == "chain_solved":
            item["type"] = "resolve"
        elif k == "chain_negated":
            item["type"] = "negate_activation"
        elif k == "chain_disabled":
            item["type"] = "negate_effect"
        elif k == "chain_end":
            item["type"] = "chain_end"
        elif k == "summoning":
            item["type"] = "summon_attempt"
        elif k == "summoned":
            item["type"] = "summon"
        elif k == "spsummoning":
            item["type"] = "special_summon_attempt"
        elif k == "spsummoned":
            item["type"] = "special_summon"
        elif k == "move":
            item["type"] = classify_move(e)
        elif k == "draw":
            item["type"] = "draw"
        elif k == "pay_lp":
            item["type"] = "pay_lp"
            item["amount"] = e.get("amount")
        elif k == "damage":
            item["type"] = "damage"
            item["amount"] = e.get("amount")
        elif k == "recover":
            item["type"] = "recover"
            item["amount"] = e.get("amount")
        elif k == "lpupdate":
            item["type"] = "lp_update"
            item["amount"] = e.get("lp")
        elif k == "attack":
            item["type"] = "attack_declared"
        elif k == "battle":
            item["type"] = "battle"
        elif k == "win":
            item["type"] = "win"
        elif k == "set":
            item["type"] = "set"
        elif k == "pos_change":
            item["type"] = "position_change"
        elif k == "attack_disabled":
            item["type"] = "attack_disabled"
        elif k == "field_disabled":
            item["type"] = "field_disabled"
        elif k == "new_turn":
            item["type"] = "new_turn"
        elif k == "new_phase":
            item["type"] = "new_phase"
        else:
            continue
        out.append(item)
    return out


def classify_negations(raw_events):
    """Identify summon/activation/effect negation from an engine trace.

    Returns a dict with booleans plus the codes of the negating cards. A
    pending summoning without its `summoned` confirmation counts as a negated
    summon (calibrated against 神之宣告 in cases_d6; other interruptions are
    documented as a known heuristic limit).
    """
    pending = None
    flags = {"summon_negated": False, "special_summon_negated": False,
             "activation_negated": False, "effect_negated": False,
             "negator_codes": [], "negated_codes": []}
    active_link = {}
    for e in raw_events or ():
        k = e.get("kind")
        if k in ("summoning", "spsummoning"):
            pending = (k, e.get("code"))
        elif k in ("summoned", "spsummoned"):
            pending = None
        elif k == "chain_activate":
            active_link[e.get("code")] = e
        elif k == "chain_negated":
            flags["activation_negated"] = True
            flags["negator_codes"].append(e.get("code"))
        elif k == "chain_disabled":
            flags["effect_negated"] = True
        elif k == "move" and pending is not None and e.get("code") == pending[1]:
            frm, to = _loc(e.get("from")), _loc(e.get("to"))
            if frm == LOC_MZONE and to in (LOC_GRAVE, LOC_REMOVED):
                if pending[0] == "summoning":
                    flags["summon_negated"] = True
                    flags["negated_codes"].append(e.get("code"))
                else:
                    flags["special_summon_negated"] = True
                    flags["negated_codes"].append(e.get("code"))
                pending = None
    return flags


def summarize(normalized):
    from collections import Counter
    c = Counter(e["type"] for e in normalized)
    return {"counts": dict(sorted(c.items())), "n": len(normalized)}


def of_type(normalized, etype):
    return [e for e in normalized if e["type"] == etype]


def activations(normalized):
    return [e for e in normalized if e["type"] == "activate"]
