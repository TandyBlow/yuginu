"""Compile, engine-verify and package an abstract plan as an R25.5 tactic."""
import hashlib
import json

from experiments.circular_v2.r251 import cards as C
from . import compile_plan as CP, engine_verify as EV, model as M, paths as P

OP_LABEL = {"search": "卡组检索加入手卡", "send_to_grave": "送去墓地",
            "summon_self": "自身特殊召唤", "summon_deck": "卡组特殊召唤",
            "summon_from_hand": "手卡特殊召唤", "revive": "墓地复活",
            "destroy": "破坏", "draw": "抽卡", "set_szone": "盖放魔陷",
            "normal_summon": "通常召唤", "to_deck": "返回卡组",
            "to_hand": "加入手卡", "banish": "除外", "release": "解放",
            "discard_effect": "效果丢弃"}


from .synthesize_parts import _outputs, classify_failure, components_from


def _tid(plan, start=None):
    key = json.dumps({"cards": plan.get("cards"), "steps": plan.get("steps")},
                     sort_keys=True, ensure_ascii=False, default=str)
    h = hashlib.sha256(key.encode()).hexdigest()[:10]
    return "r255-%s" % h


def verify_plan(plan, host_deck=None, run_engine=True, keep_trace=False):
    comp = CP.compile_plan(plan, host_deck=host_deck)
    if not comp.get("ok"):
        tid = _tid(plan)
        tac = M.tactic_record(
            tid, plan.get("cards") or [], [], [], [], plan.get("steps") or (),
            _outputs(plan), external=plan.get("external") or (), level="T3",
            status="resource_unsatisfied",
            meta={"plan": plan, "compile_errors": comp.get("errors"),
                  "required_main": comp.get("required_main"),
                  "required_extra": comp.get("required_extra")})
        return {"ok": False, "level": "T3", "status": "resource_unsatisfied",
                "failure": "compile_error", "tactic": tac, "compile": comp,
                "replay": None, "plan": plan}
    res = None
    if run_engine:
        env = comp["opp_env"]
        res = EV.replay(
            comp["deck"], comp["hand"], comp["engine_steps"],
            opp_actions=env.get("opp_actions") or (),
            opp_hand=env.get("opp_hand") or (),
            opp_mzone=env.get("opp_mzone") or (),
            opp_szone=env.get("opp_szone") or (),
            opp_deck=env.get("opp_deck"),
            seed=7, label=_tid(plan))
    checks = EV.check_outcome(res, comp["checks"]) if res is not None else {}
    executed = bool(res and res.get("ok") and
                    res.get("unclosed_steps", 0) == 0 and
                    res.get("unclosed_opp", 0) == 0 and
                    not res.get("core_errors"))
    passed = bool(executed and comp["checks"] and all(checks.values()))
    if not run_engine:
        level, status, failure = "T3", "plan", None
    elif passed:
        level, status, failure = "T5", "engine_verified", None
    elif executed:
        level, status = "T4", "engine_executed"
        failure = "expected_payoff_missing"
    else:
        level, status = "T3", "engine_failed"
        failure = classify_failure(res, checks)
    eng = None
    if res is not None:
        eng = {
            "ok": bool(res.get("ok")), "executed": executed,
            "unclosed_steps": res.get("unclosed_steps"),
            "unclosed_opp": res.get("unclosed_opp"),
            "mismatch": res.get("mismatch"),
            "error": res.get("error"),
            "core_errors": res.get("core_errors"),
            "checks": checks, "checks_all": passed,
            "trace": res.get("trace") if keep_trace else
            [{"prompt": t.get("prompt"), "label": t.get("label"),
              "note": t.get("note")} for t in (res.get("trace") or ())],
            "events": res.get("events"), "zones": res.get("zones"),
            "final": res.get("final"),
            "hand_sent": res.get("hand_sent"),
            "deck_snapshot": {"main": comp["deck"]["main"],
                              "extra": comp["deck"]["extra"]},
            "hand_initial": comp["hand"],
            "hand_required": comp["hand_required"],
            "fillers": comp["deck_fillers"],
            "engine_steps": comp["engine_steps"],
        }
    tid = _tid(plan)
    H = [{"slot": "hand", "cid": int(c), "zone": "HAND",
          "role": "opening"} for c in comp["hand_required"]]
    D = [{"slot": "deck", "cid": int(k), "count": v,
          "role": "required_or_target"}
         for k, v in sorted(comp["required_main"].items())]
    E = [{"slot": "extra", "cid": int(k), "count": v, "role": "extra_material"}
         for k, v in sorted(comp["required_extra"].items())]
    locks = []
    for s in plan.get("steps") or ():
        cid = s.get("card")
        for a in SM_actions(cid):
            if a["eid"] == s.get("effect") and str(a.get("hopt_n")) == "1" \
                    and a["hopt"] not in [x.get("key") for x in locks]:
                locks.append({"key": a["hopt"], "cid": int(cid),
                              "eid": a["eid"], "limit": 1,
                              "label": "同名卡效果1回合1次候选"})
    tac = M.tactic_record(
        tid, plan.get("cards") or [], H, D, E, plan.get("steps") or (),
        _outputs(plan), external=plan.get("external") or (), locks=locks,
        components=components_from(plan, comp), level=level, status=status,
        engine=eng, meta={
            "plan": plan, "roles": comp["roles"],
            "required_main": comp["required_main"],
            "required_extra": comp["required_extra"],
            "deck_size": len(comp["deck"]["main"]),
            "failures": [failure] if failure else [],
            "host_incremental": comp.get("host"),
            "support_log": plan.get("support_log") or [],
            "checks": comp["checks"],
        })
    result = {"ok": passed, "level": level, "status": status,
              "failure": failure, "tactic": tac, "compile": comp,
              "replay": res if keep_trace else None, "plan": plan}
    if keep_trace and res is not None:
        result["replay_full"] = res
    return result


def SM_actions(cid):
    from . import semantics as SM
    return SM.card_actions(int(cid)) if cid is not None else ()
