"""Classify field removal and opponent-grave banish."""
from . import model as M
from . import v2_support as S
from .v2_discard import discard_cap
from .v2_negate import _NEG, _opponent_target, has_erase

_REMOVE = {"Destroy": "destroy", "Remove": "banish",
           "SendtoGrave": "send_grave", "SendtoHand": "to_hand",
           "SendtoDeck": "to_deck", "Release": "other_leave"}


def _calls(direct):
    return (direct.get("handlers") or {}).get("operation", {}).get("calls") \
        or []


def _args_locs(args):
    out = set()
    for a in args or ():
        s = str(a).replace("(", " ").replace(")", " ").replace("+", " ")
        out.update(x for x in s.split() if x.startswith("LOCATION_"))
    return out


def _has_negate(direct):
    return any(n in S.call_names(direct) for n in _NEG)


def _side_ok(direct):
    t = (direct.get("target") or {}).get("side")
    return t in ("opponent", "either") or _opponent_target(direct)


def _target_groups(direct):
    groups = {}
    for c in direct.get("calls") or ():
        if c.get("name") not in ("SelectTarget", "SelectMatchingCard",
                                 "IsExistingTarget", "IsExistingMatchingCard",
                                 "GetMatchingGroup", "GetFieldGroup"):
            continue
        args = c.get("args") or []
        locs = _args_locs(args)
        opp = _opponent_target(direct)
        for i, a in enumerate(args):
            if "1-tp" in str(a):
                opp = True
            if str(a) == "0" and i + 1 < len(args) \
                    and "LOCATION_" in str(args[i + 1]):
                opp = True
        if opp:
            groups[tuple(sorted(locs))] = groups.get(tuple(sorted(locs)), 0) + 1
    return groups


def _scope_and_count(direct):
    groups = _target_groups(direct)
    opcalls = _calls(direct)
    has_destroy = any(c.get("name") in ("Destroy", "Remove")
                      for c in opcalls)
    has_random = any(c.get("name") == "RandomSelect" for c in opcalls)
    multi_select = any(
        c.get("name") in ("SelectMatchingCard", "SelectTarget")
        and len(c.get("args") or ()) >= 7
        and str(c.get("args")[6]).isdigit() and int(c.get("args")[6]) > 1
        for c in opcalls)
    if has_destroy and any(c.get("name") == "GetMatchingGroup"
                           for c in opcalls) and not has_random:
        return "all", "all"
    if len(groups) >= 2 or multi_select:
        return "multi", max(1, len(groups))
    t = direct.get("target") or {}
    if t.get("scope") == "multi" or (t.get("max") and max(t["max"]) > 1):
        return "multi", max(t["max"]) if t.get("max") else 2
    return "single", 1


def _zone_label(direct):
    locs = set((direct.get("target") or {}).get("locations") or ())
    for c in _calls(direct):
        locs.update(_args_locs(c.get("args")))
    if not locs:
        return "unknown"
    order = ["LOCATION_MZONE", "LOCATION_SZONE", "LOCATION_ONFIELD",
             "LOCATION_HAND", "LOCATION_GRAVE", "LOCATION_DECK",
             "LOCATION_REMOVED", "LOCATION_EXTRA"]
    return "+".join(x.replace("LOCATION_", "") for x in order if x in locs)


def _opp_locs(direct):
    out = set()
    for c in direct.get("calls") or ():
        name = c.get("name")
        args = c.get("args") or []
        side = "unknown"
        if name in ("SelectTarget", "SelectMatchingCard") and len(args) >= 5:
            s_l, o_l = args[3], args[4]
            if "LOCATION_" in str(s_l) and "LOCATION_" in str(o_l):
                side = "either"
            elif "LOCATION_" in str(o_l):
                side = "opponent"
            elif "1-tp" in str(args[2]):
                side = "opponent"
        elif name in ("IsExistingTarget", "IsExistingMatchingCard") \
                and len(args) >= 4:
            if "LOCATION_" in str(args[3]):
                side = "opponent"
        elif name in ("GetMatchingGroup", "GetMatchingGroupCount") \
                and len(args) >= 4:
            if "LOCATION_" in str(args[3]):
                side = "opponent"
        elif name in ("GetFieldGroup", "GetFieldGroupCount") and len(args) >= 3:
            if "LOCATION_" in str(args[2]):
                side = "opponent"
        if side == "opponent":
            out.update(_args_locs(args))
        elif side == "either":
            out.update(x for x in _args_locs(args) if x in (
                "LOCATION_ONFIELD", "LOCATION_MZONE", "LOCATION_SZONE",
                "LOCATION_GRAVE"))
    return out


def _state(record):
    kind = record.get("kind") or ""
    if kind in ("continuous", "field", "single"):
        return "needs_setup"
    if kind == "quick":
        ev = record.get("event_codes") or ()
        return "conditional_on_event" if any("CHAINING" in e for e in ev) \
            else "activatable_now"
    if kind.startswith("trigger"):
        return "needs_setup"
    return "activatable_now" if kind == "ignition" else "needs_setup"


def classify_removal(card_id, meta, record, direct):
    if _has_negate(direct) or has_erase(direct):
        return []
    opcalls = _calls(direct)
    rcall = [c for c in opcalls if c.get("name") in _REMOVE]
    if not rcall or not _side_ok(direct):
        return []
    opp = _opp_locs(direct)
    locs = _zone_label(direct)
    hand = "HAND" in locs or "LOCATION_HAND" in opp
    field = any(x in opp for x in ("LOCATION_MZONE", "LOCATION_ONFIELD",
                                   "LOCATION_SZONE", "LOCATION_EMZONE"))
    grave_only = "LOCATION_GRAVE" in opp and not field and not hand \
        and "LOCATION_DECK" not in opp
    subtypes = sorted({_REMOVE[c.get("name")] for c in rcall})
    primary = next((s for s in ("destroy", "banish", "send_grave",
                                "to_hand", "to_deck", "other_leave")
                    if s in subtypes), subtypes[0])
    scope, count = _scope_and_count(direct)
    caps = []
    if hand:
        dc = discard_cap(card_id, meta, record, direct, scope,
                         side_ok=True, target_info=direct.get("target"))
        if dc:
            caps.append(dc)
    if grave_only and primary == "banish":
        kind = "grave_banish"
    elif field or "LOCATION_GRAVE" in opp or "LOCATION_DECK" in opp:
        kind = "removal"
    else:
        kind = ""
    if kind:
        tgt = S.target_fields(direct, default_side="opponent")
        cap = M.Capability(
            kind=kind, card_id=card_id, card_name=meta.get("name", ""),
            effect_id=record.get("effect_id", ""), source="v2_ast",
            evidence="V0_v2_ast", state=_state(record),
            subtypes=tuple(subtypes),
            conditions=S.conditions_list(record, direct),
            response_events=S.response_events(record),
            timing=S.timing_label(record), costs=S.costs_list(record, direct),
            resolution=list(subtypes),
            target_zone="+".join(sorted(x.replace("LOCATION_", "")
                                        for x in opp)) or locs or "MZONE",
            target_scope=scope, target_count=count,
            duration=S.duration_label(record, direct),
            uses=S.uses_label(record), removal_subtype=primary,
            activation_group="%d:%s:removal" % (
                card_id, record.get("effect_id", "")),
            multi_card=(count == "all" or (isinstance(count, int) and count > 1)),
            branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
            tags=(["also_hand"] if hand else []) +
                 (["grave_component"] if "GRAVE" in locs and kind == "removal"
                  else []),
            raw_handler=",".join((record.get("handlers") or {}).values()),
            extra={"target_side": tgt["target_side"],
                   "target_groups": len(_target_groups(direct))})
        caps.append(cap)
    return caps
