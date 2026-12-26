"""Step-driven prompt matching for real ocgcore, incl. Link/Synchro/Fusion."""
from experiments.circular_v2.r252 import prompt_match as PM
from experiments.circular_v2.r255.engine_prompts import PASS_PREF, _pass
from .engine_pending import EXTRA_OPS, pending  # noqa
from . import option_intent as OI

__all__ = ["EXTRA_OPS", "pending", "choose"]


def _consume_one(pending_list, raw, kinds=None):
    for i, req in enumerate(pending_list):
        if kinds is not None and req.get("kind") not in kinds:
            continue
        if req.get("cid") is None:
            ch = PM.choose_first(raw, ("select",)) or raw[0]
            pending_list.pop(i)
            return ch
        ch = PM.find_card(raw, req["cid"], zone=req.get("zone"))
        if ch is not None:
            pending_list.pop(i)
            return ch
    return None


def _consume_combined(pending_list, raw, kind):
    """Consume all pending entries of kind if one label lists them together."""
    want = sorted(r["cid"] for r in pending_list if r.get("kind") == kind)
    if not want:
        return None
    for c in raw:
        got = sorted(code for code, _ in PM.label_cards(c["label"]))
        if got == want:
            pending_list[:] = [r for r in pending_list if r.get("kind") != kind]
            return c
    return None


def _pick_unselect(pending_list, raw):
    for c in raw:
        lab = c["label"]
        if not lab.startswith("unselect_pick"):
            continue
        for i, req in enumerate(pending_list):
            if req.get("cid") is not None and _code_in(lab, req["cid"]):
                pending_list.pop(i)
                return c
    for c in raw:
        if c["label"].startswith(("finish", "unselect_finish", "cancel")):
            return c
    return None


def _main_for(step, raw):
    op = step.get("op")
    if op == "normal_summon":
        return PM.find_prefix_card(raw, ("summon",), step["card"])
    if op in EXTRA_OPS:
        cid = step.get("target")
        c = PM.find_prefix_card(raw, ("spsummon",), cid)
        if c is None and op == "fusion_summon":
            c = PM.find_prefix_card(raw, ("activate",), step.get("card"))
        return c
    if op in ("activate", "trigger"):
        return PM.find_prefix_card(raw, ("activate", "spsummon"), step["card"])
    return None


def _start(st, step):
    st["started"] = True
    st["or_op"] = step.get("or_op")
    st["pending"] = pending(step)
    if not st["pending"]:
        st["idx"] += 1
        st["started"] = False


def choose(name, raw, st, is_self, self_st, opp_st):
    """Return (choice, note). st is the active side's step state."""
    step = st["steps"][st["idx"]] if st["idx"] < len(st["steps"]) else None
    if name == "SELECT_IDLECMD":
        while step is not None and not st["started"] and \
                step.get("op") == "trigger":
            c = _main_for(step, raw)
            if c is not None:
                _start(st, step)
                return c, "start_trigger"
            if opp_st["idx"] < len(opp_st["steps"]) or opp_st["started"]:
                return _pass(raw) or raw[0], "idle_pass_wait_opp"
            st["idx"] += 1
            step = st["steps"][st["idx"]] if st["idx"] < len(st["steps"]) else None
        if step is not None and not st["started"]:
            c = _main_for(step, raw)
            if c is not None:
                _start(st, step)
                return c, "start_" + str(step.get("op"))
            if is_self and opp_st["idx"] < len(opp_st["steps"]):
                return _pass(raw) or raw[0], "idle_pass_wait_opp"
            return None, "plan_step_not_offered"
        return _pass(raw) or raw[0], "idle_pass"
    if name == "SELECT_CHAIN":
        if step is not None and not st["started"] and \
                step.get("op") in ("trigger", "activate", "fusion_summon"):
            c = PM.find_chain(raw, step["card"])
            if c is not None:
                _start(st, step)
                return c, "chain_start"
        return _pass(raw) or raw[0], "chain_pass"
    if name == "SELECT_PLACE":
        return raw[0], "place"
    if name == "SELECT_POSITION":
        return PM.choose_first(raw, ("position:1", "position:0x1")) or raw[0], "position"
    if name == "SELECT_EFFECTYN":
        target = (step.get("card") or step.get("target")) if step else None
        if target is not None and not st["started"]:
            c = PM.find_effectyn(raw, target, True)
            if c is not None:
                _start(st, step)
                return c, "effectyn_yes"
        if target is not None and st["started"] and not st["pending"]:
            c = PM.find_effectyn(raw, target, True)
            if c is not None:
                return c, "effectyn_yes_late"
        c = PM.find_effectyn(raw, target, False) if target is not None else None
        if c is None:
            c = next((x for x in raw if x["label"].startswith("no")), None)
        return c or raw[0], "effectyn_no"
    if name in ("SELECT_UNSELECT_CARD", "SELECT_MULTI"):
        if st["started"] and st["pending"]:
            c = _pick_unselect(st["pending"], raw)
            if c is not None and c["label"].startswith("unselect_pick"):
                if not st["pending"]:
                    st["idx"] += 1
                    st["started"] = False
                return c, "unselect_pick"
            c2 = _consume_one(st["pending"], raw)
            if c2 is not None:
                if not st["pending"]:
                    st["idx"] += 1
                    st["started"] = False
                return c2, "pending_multi"
        return PM.choose_first(raw, ("finish",)) or _pass(raw) or raw[0], "multi_pass"
    if name == "SELECT_CARD":
        if st["started"] and st["pending"]:
            c = _consume_combined(st["pending"], raw, "material")
            if c is None:
                c = _consume_combined(st["pending"], raw, "fusion_target")
            if c is None:
                # synchro: tuner first if present
                kinds = None
                if step and step.get("op") == "synchro_summon":
                    from experiments.circular_v2.r251 import cards as C
                    tuner = next((r["cid"] for r in st["pending"]
                                  if r.get("kind") == "material" and
                                  C.is_tuner(r["cid"])), None)
                    if tuner is not None:
                        c = PM.find_card(raw, tuner)
                        if c is not None:
                            st["pending"] = [r for r in st["pending"]
                                             if r.get("cid") != tuner]
                if c is None:
                    c = _consume_one(st["pending"], raw)
            if c is not None:
                if not st["pending"]:
                    st["idx"] += 1
                    st["started"] = False
                return c, "pending_card"
        return PM.choose_first(raw, ("select",)) or _pass(raw) or raw[0], "card_fallback"
    if name == "SELECT_SUM":
        if st["started"] and st["pending"]:
            c = _consume_one(st["pending"], raw)
            if c is not None:
                if not st["pending"]:
                    st["idx"] += 1
                    st["started"] = False
                return c, "select_sum"
        return _pass(raw) or raw[0], "sum_fallback"
    if name in ("SELECT_OPTION", "ANNOUNCE_NUMBER"):
        c = OI.pick_option(raw, st.get("or_op"))
        if c is not None:
            return c, "option_intent"
        return PM.choose_first(raw, ("option",)) or raw[0], "option"
    return _pass(raw) or raw[0], "auto_pass"
