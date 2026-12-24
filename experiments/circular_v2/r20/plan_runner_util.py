"""Helpers for plan execution: observation codes, failure classes, repair."""
from ..r16.verify_route import verify_route
from ..r18.search_runner import run_search

VIEWER = 1


def _obs_codes(obs):
    out = {}
    if not obs:
        return out
    z = obs.get("zones") or {}
    for p in ("0", "1"):
        zp = z.get(str(p), {})
        out[f"{p}:hand"] = {int(c.get("code", 0)) for c in zp.get("hand") or []}
        out[f"{p}:mzone"] = {int(c.get("code", 0)) for c in zp.get("mzone") or []}
        out[f"{p}:szone"] = {int(c.get("code", 0)) for c in zp.get("szone") or []}
        out[f"{p}:grave"] = {int(c.get("code", 0)) for c in zp.get("grave") or []}
        out[f"{p}:extra"] = {int(c.get("code", 0)) for c in zp.get("extra") or []}
    return out


def _can_skip(op, obs, viewer=VIEWER):
    if not op.get("produces_codes"):
        return False
    oc = _obs_codes(obs)
    produced = set(int(c) for c in op["produces_codes"])
    present = (produced & (oc.get(f"{viewer}:hand", set()) |
                           oc.get(f"{viewer}:mzone", set()) |
                           oc.get(f"{viewer}:szone", set()) |
                           oc.get(f"{viewer}:grave", set())))
    if not present:
        return False
    for r in op.get("refs") or []:
        loc = r.get("location")
        key = {2: "hand", 4: "mzone", 8: "szone", 16: "grave",
               64: "extra"}.get(loc)
        if key and r["code"] in oc.get(f"{viewer}:{key}", set()):
            return False
    return True


def _fail_class(div, obs0, obs1, had_random=False):
    if had_random:
        return "random"
    if not div:
        return "unknown"
    reason = div.get("reason")
    if reason == "no_match":
        op = div.get("wanted") or {}
        refs = op.get("refs") or []
        flat0 = set().union(*[set(v) for v in obs0.values()]) if obs0 else set()
        flat1 = set().union(*[set(v) for v in obs1.values()]) if obs1 else set()
        for r in refs:
            c = int(r.get("code", 0))
            if c in flat1:
                return "response_mapping"
            if c in flat0:
                return "resource_consumed"
        if op.get("preconditions", {}).get("requires_normal"):
            return "rule_limit"
        return "condition_false"
    if reason in ("unexpected_prompt", "forced_chain_unmatched",
                  "plan_finished"):
        return "unexpected_effect"
    if reason in ("unsupported", "no_legal", "limit"):
        return "rule_limit"
    return "response_mapping"


def _verify(spec, route, viewer, corpus):
    try:
        chk = verify_route(spec, route, viewer, corpus=corpus)
        win = chk.get("win") or {}
        ok = bool(chk.get("ok") and win.get("status") == "WIN_SELF")
        return {"ok": ok, "reason": chk.get("reason"),
                "win": win, "final_lp": (chk.get("final") or {}).get("lp")}
    except Exception as exc:
        return {"ok": False, "reason": f"{type(exc).__name__}: {exc}"}


def apply_repair(spec, result, deepest, root_prefix, viewer, corpus,
                 repair_budget, repair_time):
    pref = deepest or root_prefix
    rec = run_search(spec, prefix=pref, player=viewer, algo="H1",
                     budget=int(repair_budget),
                     time_limit=float(repair_time),
                     information_mode="public_info", verify=True,
                     corpus=corpus)
    rep = rec.get("independent_replay") or {}
    repair_win = bool(rec.get("found") and rep.get("ok") and
                      (rep.get("win") or {}).get("status") == "WIN_SELF")
    result["repair"] = {
        "attempted": True, "budget": int(repair_budget),
        "time_limit": float(repair_time), "prefix_len": len(pref),
        "status": rec.get("status"), "win": repair_win,
        "route_len": len(rec.get("route") or []),
        "elapsed_sec": (rec.get("stats") or {}).get("elapsed_sec")}
    if repair_win:
        result.update(ok=True, status="WIN_VIA_REPAIR",
                      route=rec.get("route"),
                      route_len=len(rec.get("route") or []),
                      verified={"ok": True,
                                "source": "run_search_independent_replay"})
    return result


def initial_pending(plan, viewer):
    ops = plan.get("ops") or []
    return [o["op_id"] for o in ops
            if (o.get("preconditions", {}).get("turn_player") in (None, viewer)
                and (o.get("preconditions", {}).get("turn_count") or 1) >= 1)]


def error_result(plan, tier, t0, exc):
    import time
    import traceback
    return {"ok": False, "status": "ERROR",
            "error": f"{type(exc).__name__}: {exc}", "tier": tier,
            "traceback": traceback.format_exc()[-1200:],
            "tactic_id": plan.get("tactic_id"),
            "elapsed_sec": round(time.perf_counter() - t0, 3)}
