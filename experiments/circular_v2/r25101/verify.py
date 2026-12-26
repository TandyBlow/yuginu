"""Engine verification wrappers with unified status codes."""
from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r2510 import engine_bind as EB
from experiments.circular_v2.r2510 import engine_verify as EV


def verify_route(pool, route, variants=(0, 1), max_prompts=320,
                 record_trace=True):
    ev = EV.verify_route(pool, route, variants=variants,
                         max_prompts=max_prompts, record_trace=record_trace)
    out = dict(route)
    out["engine_verify"] = ev
    out["status"] = FK.VERIFIED if ev.get("ok") else FK.ENGINE_REJECTED
    return out


def verify_route_status(pool, route, **kw):
    rec = verify_route(pool, route, **kw)
    return {"route_id": rec.get("route_id"), "status": rec["status"],
            "ok": bool(rec["engine_verify"].get("ok")),
            "failure_reason": _failure(rec["engine_verify"]),
            "record": rec}


def _failure(ev):
    if ev.get("ok"):
        return None
    for v in ev.get("variants") or ():
        if not v.get("ok"):
            return v.get("mismatch") or v.get("binding_error") or "variant_failed"
    return ev.get("failure_reason")


def replay_consistency(pool, route, seed=7):
    binding = EB.bind_slots(pool, route, filler_variant=0)
    if not binding.get("ok"):
        return {"ok": False, "error": binding}
    steps = EV.steps_to_engine(route, binding)
    checks = EV.final_checks(route)
    deck = {"main": binding["main"], "extra": binding["extra"]}
    return EV.replay_consistency(deck, binding["hand"], steps, checks, seed=seed)


def verify_simple(deck, hand, steps, checks, seed=7, option_mode="first",
                  max_prompts=200):
    r = EV.run_once(deck, hand, steps, checks, seed=seed,
                    option_mode=option_mode, max_prompts=max_prompts)
    return {"ok": bool(r.get("ok")), "executed": bool(r.get("executed")),
            "checks": r.get("checks"), "mismatch": r.get("mismatch"),
            "status": FK.VERIFIED if r.get("ok") else FK.ENGINE_REJECTED,
            "zones": r.get("zones"), "events": r.get("events"),
            "move_log": r.get("move_log")}


def neutral_fillers(pool, **kw):
    return EB._neutral_fillers(pool, **kw)
