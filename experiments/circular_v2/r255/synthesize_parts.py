"""Failure classification and packaging helpers for synthesize."""
from . import model as M

OP_LABEL = {"search": "卡组检索加入手卡", "send_to_grave": "送去墓地",
            "summon_self": "自身特殊召唤", "summon_deck": "卡组特殊召唤",
            "summon_from_hand": "手卡特殊召唤", "revive": "墓地复活",
            "destroy": "破坏", "draw": "抽卡", "set_szone": "盖放魔陷",
            "normal_summon": "通常召唤", "to_deck": "返回卡组",
            "to_hand": "加入手卡", "banish": "除外", "release": "解放",
            "discard_effect": "效果丢弃"}

def classify_failure(res, checks):
    if res is None:
        return "not_attempted"
    if res.get("error"):
        return "engine_exception"
    mm = res.get("mismatch") or {}
    reason = mm.get("reason")
    if reason == "unsupported_prompt":
        return "engine_protocol_unsupported"
    if reason == "duel_ended":
        return "engine_duel_ended"
    if reason == "plan_step_not_offered":
        step = mm.get("step") or {}
        if step.get("op") == "trigger":
            return "trigger_not_offered"
        if step.get("op") == "activate":
            return "activation_not_offered"
        if step.get("op") == "normal_summon":
            return "summon_not_offered"
        return "step_not_offered"
    if reason == "empty_prompt":
        return "engine_protocol_unsupported"
    if res.get("unclosed_steps", 0) > 0 or res.get("unclosed_opp", 0) > 0:
        return "plan_steps_unfinished"
    if checks and not all(checks.values()):
        failed = [k for k, v in checks.items() if not v]
        return "expected_payoff_missing:" + ",".join(failed[:4])
    return "unknown"


def components_from(plan, comp):
    roles = comp.get("roles") or {}
    zf = plan.get("zones") or {}
    final = {}
    for z in ("hand", "field", "grave", "szone", "removed", "extra"):
        for cid_s in (zf.get(z) or {}):
            final.setdefault(int(cid_s), z)
    out = []
    for cid_s, rs in roles.items():
        cid = int(cid_s)
        primary = next((r for r in rs if r in (
            "start", "activate_effect", "trigger_effect", "normal_summon",
            "auto_completed_support", "cost", "deck_selected", "target")),
            rs[0])
        zone = "HAND" if "opening_hand" in rs else (
            "DECK" if "deck_selected" in rs or
            "auto_completed_support" in rs else "UNKNOWN")
        when = []
        for i, s in enumerate(plan.get("steps") or ()):
            if int(s.get("card") or 0) == cid or \
                    cid in [int(x) for x in (s.get("targets") or ())] or \
                    cid in [int(x) for x in (s.get("search") or ())] or \
                    cid in [int(x) for x in (s.get("discard") or ()) if x]:
                when.append(i + 1)
        consumed = final.get(cid) in ("grave", "removed") or \
            "cost" in rs or "discarded" in rs
        out.append(M.component(
            cid, primary, zone=zone, when=when, consumed=consumed,
            payoff=("trigger_effect" in rs or "activate_effect" in rs),
            tasks=rs))
    return out


def _outputs(plan):
    outs = []
    wanted = ("search", "send_to_grave", "summon_deck", "revive",
              "summon_from_hand", "summon_self", "destroy", "draw",
              "set_szone")
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            op = mv.get("op")
            if op not in wanted:
                continue
            t = None if op == "draw" else mv.get("target")
            outs.append({"eid": o.get("eid"), "source": o.get("card"),
                         "op": op, "target": t, "from": mv.get("from"),
                         "label": OP_LABEL.get(op, op)})
    return outs


def legacy_statuses_success(ev):
    """R25.4 predicate: any non-empty status list counted as verified."""
    return bool(isinstance(ev, dict) and ev.get("statuses"))


def verified_evaluation(ev):
    """Require engine target+full-sequence confirmation, not a bare status."""
    try:
        if not isinstance(ev, dict) or ev.get("error"):
            return False
        sts = list(ev.get("statuses") or ())
        if not sts or any(s != "engine_verified" for s in sts):
            return False
        return bool(ev.get("target_realized") and ev.get("full_sequence") and
                    ev.get("checks_all") and
                    ev.get("unclosed_steps", 0) == 0)
    except Exception:
        return False


