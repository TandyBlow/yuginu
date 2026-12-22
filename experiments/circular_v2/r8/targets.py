"""Automatic extra-deck target enumeration and outcome classification."""
from collections import Counter

from .core import (is_extra_monster, load_cards, semantic_scope)
from .material_combos import extra_material_combos


def extra_counter(spec, cards=None):
    cards = cards or load_cards()
    out = Counter()
    for c in spec.get("extra", ()):
        c = int(c)
        if is_extra_monster(cards.get(c)):
            out[c] += 1
    return out


def enumerate_targets(extra_multiset, sizes=(1, 2, 3)):
    """All multisets of extra monsters of each size, respecting copies."""
    codes = sorted(extra_multiset)
    targets = []

    def rec(i, left, picked):
        if left == 0:
            key = sorted(picked)
            targets.append({"codes": key, "size": len(key),
                            "goal": {"field": key}})
            return
        if i >= len(codes):
            return
        max_take = min(int(extra_multiset[codes[i]]), left)
        for take in range(max_take + 1):
            rec(i + 1, left - take, picked + [codes[i]] * take)

    for k in sizes:
        rec(0, k, [])
    for n, t in enumerate(targets, 1):
        t["id"] = f"t{n:04d}_s{t['size']}_" + "_".join(str(c) for c in t["codes"])
    return targets


def target_profile(facts, scope_codes, target_goal, spec=None, combo_cache=None):
    codes = [int(c) for c in target_goal.get("field", ())]
    procs = []
    unsupported = []
    impossible = []
    extra_counter = Counter(int(c) for c in (spec or {}).get("extra", ()))
    combo_cache = combo_cache if combo_cache is not None else {}
    for c in sorted(set(codes)):
        fact = facts.get(c) or {}
        proc = fact.get("procedure") or {}
        method = proc.get("method")
        procs.append({"code": c, "method": method,
                      "known": bool(proc.get("known")),
                      "unknown": list(proc.get("unknown") or ()),
                      "missing_source": bool(fact.get("missing_source"))})
        if method not in ("synchro", "xyz", "link") or not proc.get("known"):
            unsupported.append(c)
            continue
        if c not in combo_cache:
            combos = extra_material_combos(facts, scope_codes, c, max_combos=400)
            combo_cache[c] = bool(combos)
        if not combo_cache[c]:
            impossible.append(c)
    for c, need in Counter(codes).items():
        if extra_counter.get(c, 0) < need:
            impossible.append(c)
    if len(codes) > 7:
        impossible.append("field_slots>7")
    return {
        "target_codes": codes,
        "procedures": procs,
        "semantics_unsupported": sorted(set(unsupported)),
        "static_material_impossible": sorted(set(str(x) for x in impossible)),
        "statically_impossible": bool(impossible),
        "supported": not unsupported,
    }


def classify_outcome(plan_res, exec_res, profile, engine_error=False):
    if exec_res is not None and exec_res.get("solved"):
        return "engine_verified"
    if engine_error:
        return "engine_error"
    if exec_res is not None and exec_res.get("core_errors"):
        return "engine_error"
    if plan_res is not None and plan_res.get("solved"):
        return "abstract_reachable_not_engine_verified"
    if profile.get("statically_impossible"):
        return "mathematically_constrained_impossible"
    if profile.get("semantics_unsupported"):
        return "semantics_unsupported"
    st = (plan_res or {}).get("stats") or {}
    if st.get("solution") == "semantics_unsupported":
        return "semantics_unsupported"
    if plan_res is None:
        return "search_budget_exhausted"
    reason = st.get("stop_reason")
    if reason in ("expansion_limit", "time_limit", "max_depth"):
        return "search_budget_exhausted"
    if reason in ("frontier_exhausted", "goal"):
        return "abstract_model_not_found"
    return "abstract_model_not_found"


def extension_resources(facts, scope_codes, cards=None):
    """Generic resource candidates from semantics (not hand-listed names)."""
    cards = cards or load_cards()
    faceup_szone = []
    hand_keep = []
    for c in sorted({int(x) for x in scope_codes}):
        fact = facts.get(c) or {}
        db = fact.get("db") or {}
        typ = int(db.get("type", 0))
        is_monster = bool(typ & 0x1)
        is_spell = bool(typ & 0x2)
        is_trap = bool(typ & 0x4)
        effects = fact.get("effects") or ()
        can_place_self_or_other = any(
            "place_zone" in (e.get("actions") or ()) for e in effects)
        has_szone_effect = any(
            ("LOCATION_SZONE" in (e.get("source_locations") or ()) and
             (e.get("actions") or e.get("kind") in ("quick", "ignition")))
            for e in effects)
        if (is_spell or is_trap) and (can_place_self_or_other or
                                      has_szone_effect):
            faceup_szone.append(c)
        if is_monster:
            hand_usable = any(
                "LOCATION_HAND" in (e.get("source_locations") or ()) and
                (e.get("kind") in ("quick", "trigger_optional", "trigger_forced",
                                   "ignition") or e.get("self_special"))
                for e in effects)
            if hand_usable or fact.get("self_special"):
                hand_keep.append(c)
    return {"faceup_szone_candidates": sorted(set(faceup_szone)),
            "hand_keep_candidates": sorted(set(hand_keep))}
