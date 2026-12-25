"""Classify opponent-hand disruption separately from impedance."""
from . import model as M
from . import v2_support as S


def _locs(calls):
    out = set()
    for c in calls:
        for a in c.get("args") or ():
            s = str(a).replace("(", " ").replace(")", " ").replace("+", " ")
            out.update(x for x in s.split() if x.startswith("LOCATION_"))
    return out


def _state(record):
    kind = record.get("kind") or ""
    if kind in ("continuous", "field", "single"):
        return "needs_setup"
    if kind == "quick":
        ev = record.get("event_codes") or ()
        return "conditional_on_event" if any("CHAINING" in e for e in ev) \
            else "activatable_now"
    if kind in ("activate", "ignition"):
        return "needs_setup" if kind == "activate" else "activatable_now"
    return "needs_setup"


def discard_cap(card_id, meta, record, direct, scope_override=None,
                side_ok=True, target_info=None):
    opcalls = (direct.get("handlers") or {}).get("operation", {}).get("calls") \
        or []
    locs = _locs(opcalls) | set((target_info or {}).get("locations") or ())
    hand = "LOCATION_HAND" in locs
    removal = [c for c in opcalls if c.get("name") in ("SendtoGrave",
                                                       "Remove", "Destroy")]
    if not (hand and side_ok and removal):
        return None
    random = any(c.get("name") == "RandomSelect" for c in opcalls)
    rand_n = None
    for c in opcalls:
        if c.get("name") == "RandomSelect":
            for a in c.get("args") or ():
                if str(a).isdigit():
                    rand_n = int(a)
    all_flag = scope_override == "all"
    if all_flag and rand_n is not None:
        all_flag = False
    temp = any(c.get("name") == "Remove" for c in opcalls)
    tags = []
    if random:
        tags.append("random")
    if temp:
        tags.append("temporary_banish")
    cap = M.Capability(
        kind="discard", card_id=card_id, card_name=meta.get("name", ""),
        effect_id=record.get("effect_id", ""), source="v2_ast",
        evidence="V0_v2_ast", state=_state(record),
        subtypes=("random" if random else "choice",) +
                 (("temporary_banish",) if temp else ("send_grave",)),
        conditions=S.conditions_list(record, direct),
        response_events=S.response_events(record),
        timing=S.timing_label(record), costs=S.costs_list(record, direct),
        resolution=["opponent_hand_disruption"], target_zone="HAND",
        target_scope="random" if random else "choice",
        target_count="all" if all_flag else (rand_n or 1),
        duration=S.duration_label(record, direct), uses=S.uses_label(record),
        activation_group="%d:%s:discard" % (
            card_id, record.get("effect_id", "")),
        branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
        tags=tags, raw_handler=",".join(
            (record.get("handlers") or {}).values()),
        extra={"consts": [c for c in S.consts(direct)
                          if c.startswith(("TYPE_", "PHASE_"))]})
    return cap
