"""Counterexample-guided abstraction refinement over real engine runs."""
from .engine_verify import verify_plan


class ScopedRule:
    """Learned constraint tied to one target/event/provider-effect scope."""

    def __init__(self, kind, target, event, card, effect, reason, evidence):
        self.kind = kind
        self.target = int(target)
        self.event = event
        self.card = int(card)
        self.effect = effect
        self.reason = reason
        self.evidence = evidence

    def spec(self):
        return {"kind": self.kind, "target_card": self.target,
                "event": self.event, "card": self.card,
                "effect": self.effect, "reason": self.reason,
                "evidence": self.evidence}

    def __call__(self, prof, ev, ctrl):
        if self.kind == "own_summon_trigger":
            return (prof.get("card") == self.card and
                    prof.get("effect") == self.effect and
                    ev in (self.event, "EVENT_SUMMON_SUCCESS",
                           "SPECIAL_SUMMON_TO_OPPONENT") and
                    ctrl == "self")
        if self.kind == "negates_target_activation":
            return (prof.get("card") == self.card and
                    prof.get("effect") == self.effect and
                    (self.event is None or ev == self.event))
        return False


def _has_negate_cap(prof):
    for c in prof.get("provisions", {}).get("caps", ()) or ():
        if "negate" in str(c.get("name")):
            return True
    return False


def _find_step(plan, sid):
    for s in plan.get("schedule") or ():
        if s.get("sid") == sid:
            return s
    return None


def refine_from_failure(solver, plan, lv, target):
    reason = lv.get("failure_reason")
    rules = []
    bad = lv.get("prefix_bad") or {}
    s = _find_step(plan, bad.get("step"))
    if s and s.get("op") in ("trigger_effect", "chain_activate"):
        rules.append(ScopedRule(
            "own_summon_trigger", target, "EVENT_SUMMON_SUCCESS",
            s.get("card"), s.get("effect_id"),
            "engine did not activate assumed trigger in this context",
            {"verification": lv.get("verified_level"),
             "step": s.get("sid")}))
    if reason in ("target_negated", "target_activation_negated"):
        tprof = solver.profile_of(int(target), plan.get("target_effect"))
        tev = None
        for item in (tprof.get("events") or ()):
            if item.get("events"):
                tev = item["events"][0]
                break
        for s in plan.get("schedule") or ():
            if not s.get("chain") or s.get("card") == int(target):
                continue
            prof = solver.profile_of(s.get("card"), s.get("effect_id"))
            if prof and _has_negate_cap(prof) and prof.get("mandatory"):
                rules.append(ScopedRule(
                    "negates_target_activation", target, tev,
                    s.get("card"), s.get("effect_id"),
                    "provider negated target activation in engine",
                    {"verification": lv.get("verified_level"),
                     "provider_step": s.get("sid"),
                     "target_effect": plan.get("target_effect")}))
    return rules


def cegar_discover(ctx, target, cfg, effect_id=None, max_iter=4,
                   max_plans=3, verify_replay=True):
    from .planner import Solver
    rules = []
    seen_specs = set()
    log = []
    final = None
    for it in range(max_iter):
        c = dict(cfg)
        c["cegar_rules"] = tuple(rules)
        solver = Solver(ctx, c)
        plans = solver.plan_target(target, effect_id=effect_id,
                                   max_plans=max_plans)
        entry = {"iteration": it, "rules": [r.spec() for r in rules],
                 "stats": solver.budget.stats(), "plans": len(plans),
                 "attempts": []}
        if not plans:
            entry["outcome"] = "no_plan"
            log.append(entry)
            break
        new_rules = []
        chosen = None
        for pl in plans[:1]:
            res = verify_plan(pl, replay=False)
            lv = res["verification"]
            entry["attempts"].append({
                "rank": pl.get("rank"), "target_effect":
                pl.get("target_effect"), "hand":
                [h.get("card") for h in pl["initial"]["hand"]],
                "verified_level": lv["verified_level"],
                "failure_reason": lv["failure_reason"],
                "levels": lv["levels"]})
            if lv["levels"]["L2"] and lv["levels"]["L3"] and \
                    lv["levels"]["L4"] and lv["levels"]["L5"]:
                chosen = (pl, lv)
                break
            for r in refine_from_failure(solver, pl, lv, target):
                sp = r.spec()
                key = (sp["kind"], sp["event"], sp["card"], sp["effect"])
                if key not in seen_specs:
                    seen_specs.add(key)
                    rules.append(r)
                    new_rules.append(sp)
        if chosen:
            pl, lv = chosen
            if verify_replay:
                res2 = verify_plan(pl, replay=True)
                lv = res2["verification"]
            entry["outcome"] = "verified"
            entry["verified_level"] = lv["verified_level"]
            log.append(entry)
            final = {"plan": pl, "verification": lv, "iterations": it + 1,
                     "rules": [r.spec() for r in rules], "log": log,
                     "stats": solver.budget.stats()}
            break
        entry["outcome"] = "refined" if new_rules else "no_new_rule"
        entry["new_rules"] = new_rules
        log.append(entry)
        if not new_rules:
            break
    return {"final": final, "log": log, "rules": [r.spec() for r in rules]}
