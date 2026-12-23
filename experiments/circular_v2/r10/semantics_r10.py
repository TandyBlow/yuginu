"""R10 general semantic fixes layered in memory over frozen R8/R9 code."""
from ..r9 import patches as _r9_patches
from .semantics_exec import (STEP_ACTIONS as _STEP_ACTIONS, choose_r10,
                             set_originals, wanted_r10, wanted_select_r10)
from .semantics_option import (
    classify_option_text as _classify_option_text,
    multi_selections as _multi_selections,
    option_map_from_lua as _option_map_from_lua,
    system_strings as _system_strings)
from .semantics_util import (card_matches_filter, patch_references as
                             _patch_references, setcode_values)

_ORIG_EFFECT_OPS = None
_BASE_GENERATE = None
_APPLIED = {}
_ORIG_ENRICH_FACT = None
_ORIG_CHOOSE = None
_ORIG_WANTED_SELECT = None
_ORIG_WANTED_GUIDE = None
_ORIG_R9_APPLY = _r9_patches.apply


def _search_variants(state, facts, code, e, forbidden):
    from ..r8.effect_support import (can_use_effect, cost_states,
                                     effect_used, finish_effect)
    from ..r8.state import clone, select_candidates, take
    actions = e.get("actions") or ()
    if not ("special_summon" in actions and "to_hand" in actions):
        return
    if forbidden and int(code) in forbidden:
        return
    if effect_used(state, code, e) or not can_use_effect(state, facts, code, e):
        return
    sel = e.get("selection")
    if not sel or "LOCATION_DECK" not in (sel.get("locations") or ()):
        return
    for ns0, cinfo in cost_states(state, facts, code, e):
        for target in select_candidates(ns0, facts, sel, actor=code):
            if cinfo and target == cinfo.get("cost"):
                continue
            ns = clone(ns0)
            if not take(ns, "LOCATION_DECK", target):
                continue
            ns["hand"][target] += 1
            step = {"op": "search", "actor": code, "target": target,
                    "effect_id": e.get("id"), "desc_idx": e.get("desc_idx")}
            if cinfo:
                step.update(cinfo)
            yield finish_effect(ns, e, step)


def _multi_ops(state, facts, code, e, forbidden):
    from ..r8.effect_support import (can_use_effect, cost_states,
                                     effect_used, finish_effect)
    from ..r8.state import add_grave, clone, select_candidates, take
    ms = e.get("multi_selection")
    if not ms:
        return
    if forbidden and int(code) in forbidden:
        return
    if effect_used(state, code, e) or not can_use_effect(state, facts, code, e):
        return
    send_sel, add_sel = ms["send"], ms["add"]
    for ns0, cinfo in cost_states(state, facts, code, e):
        for send_code in select_candidates(ns0, facts, send_sel, actor=code):
            ns = clone(ns0)
            moved = None
            for loc in send_sel.get("locations") or ():
                if take(ns, loc, send_code):
                    moved = loc
                    break
            if moved is None:
                continue
            add_grave(ns, send_code)
            base = {"op": "send_to_grave", "actor": code, "target": send_code,
                    "from": moved, "effect_id": e.get("id"),
                    "desc_idx": e.get("desc_idx")}
            if cinfo:
                base.update(cinfo)
            yield finish_effect(clone(ns), e, dict(base))
            for add_code in select_candidates(ns, facts, add_sel, actor=code):
                ns2 = clone(ns)
                if not take(ns2, "LOCATION_DECK", add_code):
                    continue
                ns2["hand"][add_code] += 1
                st = dict(base)
                st["add_target"] = add_code
                st["add_from"] = "LOCATION_DECK"
                yield finish_effect(ns2, e, st)


def effect_ops_r10(state, facts, code, e, forbidden=frozenset()):
    actions = e.get("actions") or ()
    if e.get("multi_selection"):
        yield from _multi_ops(state, facts, code, e, forbidden)
        return
    skip_search = "special_summon" in actions and "to_hand" in actions
    for ns, step in _ORIG_EFFECT_OPS(state, facts, code, e, forbidden):
        if skip_search and step.get("op") == "search":
            continue
        yield ns, step
    yield from _search_variants(state, facts, code, e, forbidden)


def _center_variant(state, ns, step, facts):
    from ..r8.state import clone
    if step.get("op") != "normal_summon":
        return None
    zone = step.get("zone")
    if zone == 2 or 2 in ns["field"]:
        return None
    ns2 = clone(ns)
    entry = ns2["field"].pop(zone)
    ns2["field"][2] = entry
    step2 = dict(step)
    step2["zone"] = 2
    ns2["events"] = _r9_patches.events_after(facts, state, step2)
    return ns2, step2


def generate_ops_r10(state, facts, constraints=None, forbidden=frozenset()):
    base = _BASE_GENERATE
    for ns, step in base(state, facts, constraints=constraints,
                         forbidden=forbidden):
        yield ns, step
        v = _center_variant(state, ns, step, facts)
        if v is not None:
            yield v


def enrich_fact_r10(source, cid, fact):
    if _ORIG_ENRICH_FACT is not None:
        _ORIG_ENRICH_FACT(source, cid, fact)
    lua = source.raw_lua(cid) if source is not None else ""
    mapping = _option_map_from_lua(lua)
    for e in fact.get("effects", ()):
        if mapping:
            e["option_actions"] = dict(mapping)
        actions = e.get("actions") or ()
        if "send_to_grave" in actions and "to_hand" in actions and \
                e.get("selection"):
            ms = _multi_selections(lua, e.get("id"))
            if ms:
                e["multi_selection"] = ms
    return fact


def _install_r10():
    global _ORIG_EFFECT_OPS, _BASE_GENERATE, _ORIG_ENRICH_FACT, _ORIG_CHOOSE
    global _ORIG_WANTED_SELECT, _ORIG_WANTED_GUIDE
    import experiments.circular_v2.r8.actions as _actions_module
    import experiments.circular_v2.r8.actions_effects as _ae
    import experiments.circular_v2.r8.executor as _executor
    import experiments.circular_v2.r8.executor_base as _exec_base
    import experiments.circular_v2.r8.executor_select as _exec_sel
    import experiments.circular_v2.r8.guide_match as _guide_match
    import experiments.circular_v2.r8.planner as _planner
    if not _APPLIED:
        _ORIG_EFFECT_OPS = _ae.effect_ops
        _BASE_GENERATE = _actions_module.generate_ops
        _ORIG_ENRICH_FACT = _r9_patches.enrich_fact
        _ORIG_CHOOSE = _executor.PlanExecutor._choose
        _ORIG_WANTED_GUIDE = _guide_match.wanted
        _ORIG_WANTED_SELECT = _exec_sel.wanted_sequence
        _APPLIED["patched"] = True
    set_originals(_ORIG_CHOOSE, _ORIG_WANTED_GUIDE, _ORIG_WANTED_SELECT)
    _ae.effect_ops = effect_ops_r10
    _actions_module.effect_ops = effect_ops_r10
    _actions_module.generate_ops = generate_ops_r10
    _planner.generate_ops = generate_ops_r10
    _r9_patches.enrich_fact = enrich_fact_r10
    _executor.PlanExecutor._choose = choose_r10
    _guide_match.wanted = wanted_r10
    _exec_base.wanted = wanted_r10
    _exec_sel.wanted_sequence = wanted_select_r10
    import experiments.circular_v2.r9.resource_flow_sim as _rf_sim
    from .flow import simulate as _flow_simulate, summarize as _flow_summarize
    _rf_sim.simulate = _flow_simulate
    _rf_sim.summarize = _flow_summarize


def _r9_apply_wrapper(*args, **kwargs):
    out = _ORIG_R9_APPLY(*args, **kwargs)
    _install_r10()
    return out


def apply():
    _ORIG_R9_APPLY()
    _patch_references()
    _install_r10()
    _r9_patches.apply = _r9_apply_wrapper
    return {"setcode_fix": True, "center_normal_summon": True,
            "multi_action_search": True, "option_action_choice": True}
