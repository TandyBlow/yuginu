"""Generic handtrap capability extraction (no card-ID special cases)."""
from functools import lru_cache

from experiments.circular_v2.r258 import cardinfo as CI
from experiments.circular_v2.r258 import ht_core as HC
from experiments.circular_v2.r258 import ht_lua as HL


@lru_cache(maxsize=4096)
def capability(cid):
    cid = int(cid)
    meta = CI.meta(cid)
    lua_text = CI.raw_lua(cid) or ""
    lua = HL.parse(lua_text)
    lua["negate_monster_filter"] = "NegateMonsterFilter" in lua_text
    profile = HC.prof(cid)
    actions = HC.acts(cid)
    zones = set()
    for a in actions:
        zones |= {str(z).lower() for z in (a.get("zones") or ())}
    all_effects = list(profile.get("effects") or ())
    hand_hint = bool("hand" in (lua.get("ranges") or ()) or
                     "STATUS_ACT_FROM_HAND" in lua_text)
    hand_activation = "hand" in zones or (
        hand_hint and (bool(meta.get("type", 0) & (CI.T_SPELL | CI.T_TRAP)) or
                       lua.get("quick") or lua.get("trigger")))
    if hand_activation and hand_hint:
        zones.add("hand")
    if not actions and hand_hint:
        zones |= {z for z in ("hand", "mzone", "szone", "grave", "removed",
                              "extra") if z in (lua.get("ranges") or ())}
    hand_acts, sup, rows, eids = HC.hand_scope(
        profile, actions, lua, hand_activation)
    conds = set(profile.get("conditions") or ())
    for a in actions:
        conds |= set(a.get("conditions") or ())
    events = set()
    for a in actions:
        events |= {str(e).lower() for e in (a.get("events") or ())}
    events |= {"event_" + e for e in (lua.get("events") or ())}
    own_turn_only = ("own_turn_only" in conds or "own_turn" in conds or
                     (lua.get("own_turn_check") and
                      not lua.get("opp_turn_check")))
    opp_turn = bool(not own_turn_only and (
        lua.get("opp_turn_check") or "opponent_turn" in conds or
        any(a.get("external") in ("opponent_turn", "opp_monster_effect_on_field")
            for a in actions) or lua.get("quick") or lua.get("trigger") or
        any(e.startswith(("event_chaining", "event_spsummon", "event_summon",
                          "event_to_", "event_chain")) for e in events)))
    if meta.get("type", 0) & CI.T_TRAP:
        speed = ("counter_trap" if meta.get("type", 0) & 0x100000
                 else "trap_ss2")
    elif lua.get("quick") or any((a.get("kind") or "").startswith("quick")
                                 for a in actions):
        speed = "quick_effect_ss2"
    elif lua.get("trigger") or any((a.get("kind") or "").startswith("trigger")
                                   for a in actions):
        speed = "trigger_ss1"
    else:
        speed = "spell_speed_1"
    costs = []
    for a in hand_acts or actions:
        for c in a.get("costs") or ():
            item = {"kind": c.get("kind"), "zones": list(c.get("zones") or ()),
                    "self": bool(c.get("self")), "count": c.get("count")}
            if item not in costs:
                costs.append(item)
    needs = HC.needs(profile)
    target_needs = [n for n in needs if n.get("kind") in
                    ("target", "require_target")]
    target_zones = sorted({z for n in target_needs
                           for z in n.get("zones") or ()})
    hint_zones = lua.get("ranges") or []
    res = HC.resolution(lua, meta, hand_acts, sup, rows, eids, all_effects)
    res["gy_disruption"] = bool(
        (any(z == "grave" for z in target_zones) and
         (res["banish"] or res["destroy"] or res["negate_activation"] or
          res["negate_effect"])) or
        ("grave" in hint_zones and
         (res["negate_activation"] or res["negate_effect"]) and
         "event_chaining" in events))
    res["resource_exchange"] = bool(
        any(c.get("self") for c in costs) and
        (res["draw"] or res["search"] or res["self_special"] or
         res["special_summon_other"]))
    own_benefit = [k for k in ("draw", "search", "self_special",
                               "resource_exchange", "protection")
                   if res[k]]
    opp_change = [k for k in ("negate_activation", "negate_effect",
                              "negate_summon", "destroy", "banish",
                              "gy_disruption", "lock", "release", "bounce")
                  if res[k]]
    cats = []
    if hand_activation:
        if res["negate_activation"]:
            cats.append("hand_activation_negate_activation")
        if res["negate_effect"]:
            cats.append("hand_activation_effect_negate")
        if res["negate_summon"]:
            cats.append("hand_activation_summon_negate")
        if res["destroy"]:
            cats.append("destroy")
        if res["banish"]:
            cats.append("banish")
        if res["gy_disruption"]:
            cats.append("gy_disruption")
        if res["lock"]:
            cats.append("continuous_lock" if lua.get("continuous") else "lock")
        if res["draw"]:
            cats.append("draw")
        if res["resource_exchange"]:
            cats.append("resource_exchange")
        if res["protection"]:
            cats.append("protection")
        if res["self_special"] or res["special_summon_other"] or \
                res["release"]:
            cats.append("self_special_or_indirect")
        if meta.get("type", 0) & CI.T_TRAP:
            cats.append("traps_from_hand")
        if not cats:
            cats.append("other_opponent_turn_hand_effect")
        if not opp_turn:
            cats.append("own_turn_only_hand_effect")
    other_need = [n for n in needs if n.get("kind") not in
                  ("target", "slot", "state") and
                  set(n.get("zones") or ()) & {"hand", "mzone", "szone",
                                               "grave", "extra", "removed"}]
    hopt = sorted({(a.get("hopt"), a.get("hopt_n"))
                   for a in (hand_acts or actions)
                   if a.get("hopt") is not None})
    unmodeled = []
    if not lua_text:
        unmodeled.append("missing_raw_lua")
    if not actions and not all_effects:
        unmodeled.append("missing_v2_semantics")
    return {
        "cid": cid, "name": meta.get("name"), "type": meta.get("type"),
        "is_trap": bool(meta.get("type", 0) & CI.T_TRAP),
        "hand_activation": bool(hand_activation),
        "activation_zones": sorted(zones),
        "can_activate_in_opponent_turn": opp_turn,
        "own_turn_only": bool(own_turn_only),
        "timing": {"response_speed": speed, "quick": bool(lua.get("quick")),
                   "trigger": bool(lua.get("trigger")),
                   "phases": lua.get("phases") or [],
                   "events": sorted(events), "conditions": sorted(conds)},
        "opponent_event_conditions": sorted(
            e for e in events if e.startswith("event_")) +
            sorted(c for c in conds if c.startswith(("opp_", "window:"))),
        "target_scope": {"zones": target_zones,
                         "opponent_hint": lua.get("target_opp_hint"),
                         "own_hint": lua.get("target_self_hint"),
                         "needs": target_needs,
                         "chain_target": lua.get("chain_target")},
        "costs": costs,
        "use_counts": {"hopt": [{"key": k, "n": n} for k, n in hopt]},
        "resolution": res, "categories": cats,
        "interference_effect": bool(opp_change),
        "indirect_interference": bool(
            res["draw"] or res["resource_exchange"] or
            res["special_summon_other"] or res["self_special"]),
        "opponent_ability_change": opp_change,
        "own_benefit": own_benefit,
        "duration": lua.get("resets") or [],
        "self_locks": [x.get("lock") for x in profile.get("locks") or ()],
        "needed_other_hand": other_need,
        "resource_requirements": needs,
        "opponent_field_conditions": sorted(
            c for c in conds if c.startswith(("opp_", "field_"))),
        "chain_restrictions": [x for x, v in (
            ("event_chaining", "event_chaining" in events),
            ("chain_info", lua.get("get_chain_info")),
            ("chain_solving", lua.get("chain_solving")),
            ("chain_target", lua.get("chain_target"))) if v],
        "handtrap_like": bool(hand_activation and opp_turn),
        "evidence": {"lua_len": lua.get("len", 0), "actions": len(actions),
                     "eids": sorted(x for x in eids if x)},
        "confidence": "high" if lua_text and (actions or all_effects)
        else ("medium" if lua_text or actions else "low"),
        "unmodeled": unmodeled,
    }
