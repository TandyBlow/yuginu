"""Static effect/identity scans that feed dynamic role classification."""
from . import effect_parse as EP
from . import identity as ID
from . import materials as MAT

RESOURCE_KINDS = {"self_summon", "summon", "search", "to_hand",
                  "send_to_grave", "tokens", "extra_normal_summon",
                  "place_field"}
_INTERACTION_KINDS = {"destroy", "banish", "to_deck", "steal",
                      "discard_effect"}
_UTILITY_TYPES = {"level_change", "attribute_change", "grant_effect",
                  "trap_from_hand", "extra_normal_summon", "trap_same_turn",
                  "restrict_attack", "position"}



from .role_scan_helpers import (_demands_brief, _hand_cost_filter, _specific_part, _supplies_brief, MAT_empty)


def scan_card(cid, deck, cs=None):
    cs = cs or EP.card_semantics(cid)
    ident = cs["identity"]
    flags = ident["flags"]
    main_set = set(deck.get("main") or [])
    extra_set = set(deck.get("extra") or [])
    out = {
        "plus_earner": [], "interaction": [], "utility": [],
        "resource_effects": [], "trigger_post": [], "gy_active": [],
        "revive_effects": [], "hand_cost_filters": [], "material_matches": [],
        "accessed_by": [],
        "normal_summonable": bool(flags.get("monster") and
                                  not flags.get("extra_deck") and
                                  1 <= (ident.get("level") or 0) <= 4),
        "unmodeled": [], "unknown_triggers": [],
    }
    for eff in cs.get("effects") or ():
        if eff.get("unmodeled"):
            out["unmodeled"].append({"eid": eff.get("eid"),
                                     "items": eff["unmodeled"]})
        if eff.get("trigger_like") and not eff.get("trigger_subject_self") \
                and not eff.get("trigger_filter") and \
                eff.get("kind") in ("trigger_optional", "trigger_forced"):
            out["unknown_triggers"].append(eff.get("eid"))
        supplies = eff.get("supplies") or ()
        kinds = {s.get("kind") for s in supplies}
        types = {s.get("type") for s in supplies if s.get("type")}
        conds = [c.get("kind") for c in eff.get("conditions") or ()]
        base = {"eid": eff.get("eid"), "kind": eff.get("kind"),
                "active": eff.get("active"),
                "trigger_like": eff.get("trigger_like"),
                "zones": eff.get("zones"), "conditions": conds,
                "supplies": _supplies_brief(eff),
                "demands": _demands_brief(eff)}
        if any(s.get("kind") == "draw" for s in supplies):
            out["plus_earner"].append(dict(
                base, draws=[s.get("count") for s in supplies
                             if s.get("kind") == "draw"]))
        if kinds & _INTERACTION_KINDS or \
                any(s.get("kind") == "interaction" for s in supplies) or \
                any(t in ("negate_activation", "negate_effect",
                          "disable_effect", "negate_summon",
                          "negate_attack", "negate_activate",
                          "unnegatable_summon") for t in types):
            out["interaction"].append(dict(
                base, needs_window=bool(
                    eff.get("kind") in ("quick", "trigger_optional",
                                        "trigger_forced") or
                    any(c in ("requires_chain", "reaction_window")
                        for c in conds))))
        if kinds & {"utility", "extra_normal_summon", "trap_same_turn",
                    "position", "set", "place_field"} or \
                types & _UTILITY_TYPES or \
                eff.get("passive") and kinds & {"extra_normal_summon",
                                                "trap_same_turn"}:
            out["utility"].append(base)
        if kinds & RESOURCE_KINDS:
            out["resource_effects"].append(base)
            hf = _hand_cost_filter(eff)
            if hf is not None:
                out["hand_cost_filters"].append({
                    "eid": eff.get("eid"), "filter": hf,
                    "generic": MAT_empty(hf)})
        if eff.get("trigger_like") and kinds & RESOURCE_KINDS:
            if eff.get("trigger_subject_self") and \
                    "TO_GRAVE" in (eff.get("trigger_events") or []):
                out["trigger_post"].append(dict(
                    base, subtype="gy_self_trigger",
                    needs="sent to GY"))
            elif eff.get("trigger_filter") and not \
                    eff.get("trigger_subject_self"):
                out["trigger_post"].append(dict(
                    base, subtype="trigger_on_other",
                    trigger_filter=eff.get("trigger_filter"),
                    exclude_self=eff.get("trigger_exclude_self"),
                    needs="another matching event"))
            elif eff.get("trigger_subject_self"):
                out["trigger_post"].append(dict(
                    base, subtype="self_event_trigger",
                    events=eff.get("trigger_events")))
        if eff.get("active") and kinds & RESOURCE_KINDS and \
                (set(eff.get("zones") or []) & {"grave", "removed"}):
            out["gy_active"].append(base)
        if (eff.get("active") or eff.get("trigger_like")) and \
                any(s.get("kind") == "summon" and
                    set(s.get("zones") or []) & {"grave", "removed"}
                    for s in supplies):
            out["revive_effects"].append(base)
    # material availability in this extra deck
    for ecid in sorted(extra_set):
        ms = EP.card_semantics(ecid).get("materials")
        if not ms or not ms.get("parts"):
            continue
        for part in ms["parts"]:
            if not _specific_part(part):
                continue
            if MAT.part_matches(ident, part):
                out["material_matches"].append({
                    "extra": ecid, "extra_name": ID.name(ecid),
                    "kind": ms.get("kind"), "text": ms.get("text")})
                break
    # which other deck cards can access this card from deck/extra
    home = "extra" if cid in extra_set else "main"
    for ocid in sorted(main_set | extra_set):
        if ocid == cid:
            continue
        ocs = EP.card_semantics(ocid)
        for eff in ocs.get("effects") or ():
            for s in eff.get("supplies") or ():
                if s.get("kind") not in ("search", "summon", "send_to_grave",
                                         "to_hand", "set", "place_field"):
                    continue
                zones = s.get("zones") or []
                if home == "extra" and "extra" not in zones:
                    continue
                if home == "main" and not (set(zones) &
                                           {"deck", "hand", "grave",
                                            "removed"}):
                    continue
                # only from-deck access is treated as engine access
                if home == "main" and "deck" not in zones:
                    continue
                from . import effect_util as U
                if U.filter_empty(s.get("filter") or {}):
                    continue
                if ID.match_filter(ident, s.get("filter") or {}):
                    out["accessed_by"].append({
                        "card": ocid, "name": ID.name(ocid),
                        "eid": eff.get("eid"), "kind": s.get("kind"),
                        "zones": zones})
    # dedupe accessed_by
    seen, uniq = set(), []
    for a in out["accessed_by"]:
        k = (a["card"], a["eid"], a["kind"])
        if k not in seen:
            seen.add(k)
            uniq.append(a)
    out["accessed_by"] = uniq
    out["indexed"] = bool(cs.get("indexed"))
    out["v2_present"] = bool(cs.get("v2_present"))
    out["n_effects"] = len(cs.get("effects") or [])
    out["semantic_status"] = (
        "ok" if out["indexed"] and not out["unmodeled"] and
        not out["unknown_triggers"] else
        "partial" if out["indexed"] or out["v2_present"] else
        "unindexed")
    out["has_any_effect_data"] = bool(out["resource_effects"] or
                                      out["trigger_post"] or
                                      out["gy_active"] or
                                      out["interaction"] or
                                      out["utility"] or
                                      out["plus_earner"])
    return out
