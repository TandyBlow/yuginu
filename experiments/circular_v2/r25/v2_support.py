"""Shared labels and helpers for V2 capability extraction."""

_COND_CALLS = {
    "IsChainNegatable", "IsChainDisablable", "GetCurrentPhase", "GetTurnPlayer",
    "IsSummonType", "IsStatus", "GetCounter", "GetLP", "GetOverlayCount",
    "GetFieldGroupCount", "IsExistingMatchingCard", "GetLocationCount",
    "IsPlayerCanSpecialSummonCount", "CheckRemoveOverlayCard",
    "IsCanRemoveCounter", "IsActiveType", "IsPreviousLocation", "IsSetCard",
    "IsType", "IsAbleToGrave", "IsDiscardable", "IsCanBeDisabledByEffect",
    "IsFaceup", "IsControler", "GetOperationInfo", "IsHasCategory",
    "IsCanAddCounter", "IsDestructable", "IsLevelAbove", "IsLevelBelow",
    "IsExistingTarget", "IsRelateToEffect", "IsRelateToChain",
}

_COST_CALLS = {
    "SendtoGrave": "send_to_grave", "Remove": "banish", "Release": "release",
    "CheckReleaseGroup": "release", "SelectReleaseGroup": "release",
    "RemoveOverlayCard": "detach", "CheckRemoveOverlayCard": "detach",
    "DiscardHand": "discard", "PayLPCost": "pay_lp", "CheckLPCost": "pay_lp",
    "SendtoDeck": "to_deck", "SendtoHand": "to_hand",
    "RegisterFlagEffect": "flag_cost", "RemoveCounter": "remove_counter",
}


def call_names(analysis):
    return set(analysis.get("call_names") or ())


def has_call(analysis, *names):
    cs = call_names(analysis)
    return any(n in cs for n in names)


def consts(analysis):
    return set(analysis.get("consts") or ())


def has_const(analysis, *subs):
    cs = consts(analysis)
    return any(any(s in c for s in subs) for c in cs)


def filter_names(analysis):
    return " ".join(analysis.get("filter_names") or ())


def uses_label(record):
    lim = record.get("count_limit")
    props = " ".join(record.get("properties") or ())
    if lim == 1 and "NO_TURN_RESET" in props:
        return "once_per_duel"
    if lim == 1:
        return "once_per_turn"
    if lim is None:
        return "unlimited"
    return "limit_%s" % lim


def timing_label(record):
    kind = record.get("kind") or ""
    ev = record.get("event_codes") or []
    return "|".join([kind] + list(ev))


def duration_label(record, analysis):
    cs = consts(analysis)
    if any("RESET_PHASE" in c and "PHASE_END" in c for c in cs):
        return "until_end_phase"
    if any("RESET_TURN_SET" in c for c in cs):
        return "until_turn_set"
    if record.get("kind") in ("continuous", "field", "single"):
        return "while_on_field"
    return ""


def conditions_list(record, analysis):
    out = []
    for c in sorted(consts(analysis)):
        if c.startswith(("PHASE_", "TYPE_", "SUMMON_TYPE_", "EVENT_")):
            out.append(c)
    for c in sorted(call_names(analysis)):
        if c in _COND_CALLS:
            out.append(c)
    for f in sorted(analysis.get("filter_names") or ()):
        if f.startswith("aux."):
            out.append(f)
    seen = []
    for x in out:
        if x not in seen:
            seen.append(x)
    return seen[:40]


def costs_list(record, analysis):
    cost_h = (analysis.get("handlers") or {}).get("cost") or {}
    out = []
    for c in cost_h.get("calls") or ():
        name = c.get("name")
        if name in _COST_CALLS:
            out.append(_COST_CALLS[name])
        if name in ("SendtoGrave", "Remove", "SendtoDeck", "SendtoHand") \
                and any("REASON_COST" in str(a) for a in (c.get("args") or ())):
            if "send" not in out:
                out.append("cost_" + name.lower())
    if not out:
        # fall back to merged analysis when handler split is absent
        for c in analysis.get("calls") or ():
            name = c.get("name")
            if name in ("CheckReleaseGroup", "RemoveOverlayCard",
                        "CheckRemoveOverlayCard", "DiscardHand"):
                out.append(_COST_CALLS.get(name, name))
    seen = []
    for x in out:
        if x not in seen:
            seen.append(x)
    return seen


def target_fields(analysis, default_side=None):
    t = analysis.get("target") or {}
    side = t.get("side") or default_side or "unknown"
    return {
        "target_side": side,
        "target_zone": ",".join(t.get("locations") or ()),
        "target_scope": t.get("scope") or "single",
        "target_count": (t.get("max") or [1])[-1] if t.get("max") else 1,
    }


def response_events(record):
    return list(record.get("event_codes") or ())


def source_evidence(analysis, raw=False):
    if raw:
        return "V0_raw_lua"
    return "V0_v2_ast"


def helper_traced(analysis):
    return (analysis.get("helpers_traced") or 0) > 0


def branchy(analysis):
    return bool(analysis.get("branchy"))


def erase_zone(direct):
    locs = set()
    for c in direct.get("calls") or ():
        name = c.get("name")
        args = c.get("args") or []
        if name in ("SelectTarget", "SelectMatchingCard") and len(args) >= 5:
            if "1-tp" in str(args[2]) or (str(args[3]) == "0"
                                         and "LOCATION_" in str(args[4])):
                locs.update(x for x in str(args[3] + " " + args[4])
                            .replace("(", " ").replace(")", " ").split()
                            if x.startswith("LOCATION_"))
        elif name in ("IsExistingTarget", "IsExistingMatchingCard") and len(args) >= 4:
            if str(args[2]) == "0" and "LOCATION_" in str(args[3]):
                locs.update(x for x in str(args[3]).replace("(", " ")
                            .replace(")", " ").split()
                            if x.startswith("LOCATION_"))
    filt = S.filter_names(direct)
    if not locs:
        if "NegateAnyFilter" in filt:
            return "ONFIELD"
        if "NegateEffectMonsterFilter" in filt or "NegateMonsterFilter" in filt:
            return "MZONE"
        return "MZONE"
    return "+".join(sorted(x.replace("LOCATION_", "") for x in locs))
