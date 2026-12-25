"""Classify recovery, burn and direct-win capabilities."""
from . import model as M
from . import v2_support as S
from .v2_removal import _opp_locs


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


_RECOVERY_CALLS = {"Recover": "recover_lp", "Draw": "draw",
                   "SpecialSummon": "revive_gy",
                   "SpecialSummonStep": "revive_gy",
                   "SSet": "search_deck", "SendtoHand": "search_deck"}


def classify_recovery(card_id, meta, record, direct):
    op = (direct.get("handlers") or {}).get("operation") or {}
    calls = op.get("calls") or []
    kinds = []
    tgt = direct.get("target") or {}
    tgt_text = str(tgt)
    arg_text = " ".join(" ".join(c.get("args") or ()) for c in calls)
    for c in calls:
        name = c.get("name")
        if name not in _RECOVERY_CALLS and name not in ("MoveToField",
                                                         "SendtoHand"):
            continue
        k = _RECOVERY_CALLS.get(name, name.lower())
        if name == "SendtoHand" and tgt.get("side") != "opponent":
            if _opp_locs(direct):
                continue
            if any(x.get("name") in ("RandomSelect", "Remove", "Destroy")
                   for x in calls):
                continue
            if "DECK" in arg_text or "DECK" in tgt_text:
                k = "search_deck"
            else:
                k = "return_to_hand"
        elif k == "revive_gy":
            if "GRAVE" in arg_text or "GRAVE" in tgt_text:
                k = "revive_gy"
            elif "DECK" in arg_text or "DECK" in tgt_text:
                k = "summon_deck"
            else:
                continue
        elif k in ("search_deck", "movetofield", "move_tofield",
                   "place_from_deck"):
            if "DECK" not in arg_text and "DECK" not in tgt_text:
                continue
            k = "place_from_deck" if name == "MoveToField" else "search_deck"
        if k not in kinds:
            kinds.append(k)
    if not kinds or tgt.get("side") in ("opponent", "either"):
        return []
    cap = M.Capability(
        kind="recovery", card_id=card_id, card_name=meta.get("name", ""),
        effect_id=record.get("effect_id", ""), source="v2_ast",
        evidence="V0_v2_ast", state=_state(record), subtypes=tuple(kinds),
        conditions=S.conditions_list(record, direct),
        response_events=S.response_events(record),
        timing=S.timing_label(record), costs=S.costs_list(record, direct),
        resolution=list(kinds),
        target_zone=",".join(tgt.get("locations") or ()),
        target_scope=tgt.get("scope") or "single",
        target_count=(tgt.get("max") or [1])[-1] if tgt.get("max") else 1,
        duration=S.duration_label(record, direct), uses=S.uses_label(record),
        activation_group="%d:%s:recovery" % (
            card_id, record.get("effect_id", "")),
        branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
        raw_handler=",".join((record.get("handlers") or {}).values()),
        tags=["recovery"])
    return [cap]


def classify_win_burn(card_id, meta, record, direct):
    out = []
    calls = direct.get("calls") or []
    win_calls = [c for c in calls if c.get("name") == "Win"]
    setlp0 = [c for c in calls if c.get("name") == "SetLP"
              and "0" in [str(x) for x in (c.get("args") or ())]]
    if win_calls or setlp0:
        reasons = []
        for c in win_calls:
            reasons.extend(str(a) for a in (c.get("args") or ())[1:])
        cap = M.Capability(
            kind="direct_win", card_id=card_id, card_name=meta.get("name", ""),
            effect_id=record.get("effect_id", ""), source="v2_ast",
            evidence="V0_v2_ast", state="needs_setup",
            subtypes=("special_win",) if win_calls else ("lp_zero",),
            conditions=S.conditions_list(record, direct),
            response_events=S.response_events(record),
            timing=S.timing_label(record), costs=[],
            resolution=["win"] + reasons, target_zone="player",
            target_scope="self", target_count=1,
            duration=S.duration_label(record, direct), uses=S.uses_label(record),
            activation_group="%d:%s:win" % (
                card_id, record.get("effect_id", "")),
            branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
            raw_handler=",".join((record.get("handlers") or {}).values()),
            tags=["direct_win"])
        out.append(cap)
    for c in calls:
        if c.get("name") in ("Damage", "Burn"):
            amount = None
            for a in c.get("args") or ():
                if str(a).isdigit():
                    amount = int(a)
            cap = M.Capability(
                kind="burn", card_id=card_id, card_name=meta.get("name", ""),
                effect_id=record.get("effect_id", ""), source="v2_ast",
                evidence="V0_v2_ast", state=_state(record), subtypes=("effect",),
                conditions=S.conditions_list(record, direct),
                response_events=S.response_events(record),
                timing=S.timing_label(record), costs=[],
                resolution=["damage"], target_zone="player", target_scope="self",
                target_count=1, duration=S.duration_label(record, direct),
                uses=S.uses_label(record), activation_group="%d:%s:burn" % (
                    card_id, record.get("effect_id", "")),
                branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
                raw_handler=",".join((record.get("handlers") or {}).values()),
                tags=["burn"], extra={"amount": amount})
            out.append(cap)
            break
    return out


_SUMMON_CALLS = {"LinkSummon": "extra_link_summon",
                 "SynchroSummon": "extra_synchro_summon",
                 "XyzSummon": "extra_xyz_summon",
                 "FusionSummon": "extra_fusion_summon",
                 "RitualSummon": "extra_ritual_summon"}


def classify_resource(card_id, meta, record, direct):
    calls = direct.get("calls") or []
    kinds = []
    for c in calls:
        n = c.get("name")
        if n in _SUMMON_CALLS and _SUMMON_CALLS[n] not in kinds:
            kinds.append(_SUMMON_CALLS[n])
    opcalls = (direct.get("handlers") or {}).get("operation", {}).get("calls") or []
    if any(c.get("name") == "SendtoGrave" for c in opcalls):
        tgt = direct.get("target") or {}
        locs = ",".join(tgt.get("locations") or ())
        if tgt.get("side") == "self" and ("DECK" in locs or "EXTRA" in locs):
            kinds.append("send_deck_or_extra_to_grave")
    ranges = " ".join(record.get("ranges") or ())
    if any(c.get("name") in ("SpecialSummon", "SpecialSummonStep")
           for c in opcalls) and "LOCATION_HAND" in ranges:
        kinds.append("hand_self_summon")
    rcodes = set(record.get("codes") or ()) | set(
        record.get("special_codes") or ())
    if "EFFECT_SPSUMMON_PROC" in rcodes and "LOCATION_HAND" in ranges:
        kinds.append("hand_self_summon")
    if not kinds:
        return []
    cap = M.Capability(
        kind="resource", card_id=card_id, card_name=meta.get("name", ""),
        effect_id=record.get("effect_id", ""), source="v2_ast",
        evidence="V0_v2_ast", state=_state(record), subtypes=tuple(kinds),
        conditions=S.conditions_list(record, direct),
        response_events=S.response_events(record),
        timing=S.timing_label(record), costs=S.costs_list(record, direct),
        resolution=list(kinds), target_zone="extra" if any("extra" in k for k in kinds)
        else "self", target_scope="single", target_count=1,
        duration=S.duration_label(record, direct), uses=S.uses_label(record),
        activation_group="%d:%s:resource" % (
            card_id, record.get("effect_id", "")),
        branchy=S.branchy(direct), helper_traced=S.helper_traced(direct),
        raw_handler=",".join((record.get("handlers") or {}).values()),
        tags=["resource"])
    return [cap]
