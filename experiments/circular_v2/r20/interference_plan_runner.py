"""Parametric plan execution against an interrupting opponent."""
import time

from ..r16.policy import policy_decline
from ..r16.search_core import _do
from ..r17.arena import ArenaRunner
from ..r18.search_runner import run_search
from . import interference_runner as IR
from . import plan_match as PM


def run_plan_interference(spec, root, plan, card_code, viewer=1, corpus=None,
                          repair_budget=0, repair_time=5.0,
                          time_limit=6.0):
    t0 = time.perf_counter()
    ops = plan.get("ops") or []
    pending = [o["op_id"] for o in ops
               if (o.get("preconditions", {}).get("turn_player") in (None, viewer)
                   and (o.get("preconditions", {}).get("turn_count") or 1) >= 1)]
    r = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                    prefix=root, stop_gc=True)
    executed, acts, div = [], [], None
    deepest = list(root)
    start_t, start_p = r.state.get("turn_count"), r.state.get("turn_player")
    try:
        while True:
            if time.perf_counter() - t0 > time_limit:
                div = div or {"reason": "time_limit"}
                break
            win = r.win_info()
            if win:
                break
            if r.ev["kind"] != "prompt":
                div = div or {"reason": "engine_end"}
                break
            if (r.state.get("turn_count") != start_t or
                    r.state.get("turn_player") != start_p):
                div = div or {"reason": "turn_changed"}
                break
            p = r.prompt()
            legal, meta = r.legal(p)
            if meta.get("blocked") or not legal:
                div = div or {"reason": "blocked_or_no_legal"}
                break
            if p.get("player") != viewer:
                inter = IR.find_interference(legal, card_code)
                if inter is not None:
                    before = IR._resource_snap(r.snapshot2())
                    entry, retry = _do(r, inter, p)
                    after = IR._resource_snap(r.snapshot2())
                    if retry:
                        div = {"reason": "opp_retry"}
                        break
                    acts.append({
                        "step": len(executed), "prompt": p.get("name"),
                        "label": inter.get("label"),
                        "turn": r.state.get("turn_count"),
                        "lost_resources": IR.resource_diff(before, after)})
                    executed.append(entry)
                    deepest = list(root) + executed
                    continue
                ch = policy_decline(r, p, legal) or legal[0]
                entry, retry = _do(r, ch, p)
                if retry:
                    div = {"reason": "opp_retry"}
                    break
                executed.append(entry)
                deepest = list(root) + executed
                continue
            if len(legal) == 1:
                cand = PM.choose_candidates(ops, pending, p["name"], legal, "T1")
                entry, retry = _do(r, legal[0], p)
                if retry:
                    div = {"reason": "retry"}
                    break
                if cand.get("kind") == "op":
                    pending = PM.remove_op(pending, cand["op_id"])
                executed.append(entry)
                deepest = list(root) + executed
                continue
            cand = PM.choose_candidates(ops, pending, p["name"], legal, "T1")
            if cand.get("kind") == "auto":
                entry, retry = _do(r, legal[cand["choice"]], p)
                if retry:
                    div = {"reason": "auto_retry"}
                    break
                executed.append(entry)
                deepest = list(root) + executed
                continue
            choices = cand.get("choices") or []
            if not choices:
                div = {"reason": cand.get("reason", "no_match"),
                       "prompt": p.get("name"),
                       "legal": [c["label"] for c in legal][:8]}
                break
            entry, retry = _do(r, legal[choices[0][0]], p)
            if retry:
                div = {"reason": "choice_retry"}
                break
            pending = PM.remove_op(pending, cand["op_id"])
            executed.append(entry)
            deepest = list(root) + executed
        win = r.win_info()
        ok = bool(win and win.get("winner") == viewer)
        route = list(root) + executed
        out = {"method": "parametric", "win": ok,
               "verified_ok": IR._verify(spec, route, viewer, corpus) if ok
               else False,
               "activations": acts, "n_activations": len(acts),
               "divergence": div, "route_len": len(route),
               "deepest_prefix": deepest,
               "elapsed_sec": round(time.perf_counter() - t0, 3)}
        if repair_budget > 0 and not ok:
            t1 = time.perf_counter()
            sr = run_search(spec, prefix=deepest, player=viewer, algo="H1",
                            budget=int(repair_budget),
                            time_limit=float(repair_time),
                            information_mode="public_info", verify=True,
                            corpus=corpus)
            rep = sr.get("independent_replay") or {}
            rwin = bool(sr.get("found") and rep.get("ok") and
                        (rep.get("win") or {}).get("status") == "WIN_SELF")
            out["repair"] = {
                "budget": int(repair_budget), "time_limit": float(repair_time),
                "prefix_len": len(deepest), "status": sr.get("status"),
                "win": rwin, "route_len": len(sr.get("route") or []),
                "expansions": (sr.get("stats") or {}).get("decision_expansions"),
                "elapsed_sec": round(time.perf_counter() - t1, 3)}
            out["win_via_repair"] = rwin
        out["method"] = ("parametric_repair" if repair_budget > 0
                         else "parametric")
        return out
    except Exception as exc:
        return {"method": "parametric", "win": False, "verified_ok": False,
                "activations": acts, "divergence": {
                    "reason": f"{type(exc).__name__}: {exc}"},
                "elapsed_sec": round(time.perf_counter() - t0, 3)}
    finally:
        r.close()
