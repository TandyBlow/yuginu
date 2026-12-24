"""Execute a parametric plan on the real engine with R17 arena rollback."""
import time

from ..r16.policy import policy_decline
from ..r16.search_core import _do
from ..r16.turns import prefix_to_turn
from ..r17.arena import ArenaRunner
from ..r17.backend import shared_corpus_instance
from ..r19 import fairness as F
from .plan_api import execute_tactic  # noqa: F401
from .plan_extract import build_plan
from .plan_match import choose_candidates, remove_op
from .plan_runner_util import (_can_skip, _fail_class, _obs_codes, _verify,
                               apply_repair, error_result, initial_pending)

VIEWER = 1


def run_plan(spec, plan, viewer=VIEWER, root_prefix=None, tier="T1",
             repair_budget=0, repair_time=3.0, time_limit=None,
             max_nodes=800, max_steps=500, information_mode="public_info",
             corpus=None, max_alt=None):
    t0 = time.perf_counter()
    corpus = corpus or shared_corpus_instance()
    if root_prefix is None:
        adv = prefix_to_turn(spec, player=viewer, corpus=corpus)
        root_prefix = list(adv.get("prefix") or [])
    ops = plan.get("ops") or []
    pending0 = initial_pending(plan, viewer)
    runner = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                         prefix=root_prefix, stop_gc=True)
    start_turn = runner.state.get("turn_count")
    start_player = runner.state.get("turn_player")
    obs0 = F.public_observation_strict(runner.snapshot2(), viewer)
    deepest = {"depth": -1, "prefix": list(root_prefix), "div": None,
               "obs": obs0}
    had_random = [False]
    stats = {"nodes": 0, "steps": 0, "reorders": 0, "skips": 0,
             "auto": 0, "decisions": 0, "substitutions": 0,
             "ops_consumed": 0}
    deadline = None if time_limit is None else time.perf_counter() + time_limit
    alt_cap = max_alt or (1 if tier in ("T0", "T1") else
                          (2 if tier == "T2" else 4))
    result = {}

    def note_fail(div, prefix, obs):
        d = len(prefix)
        if d > deepest["depth"]:
            deepest.update(depth=d, prefix=list(prefix), div=div, obs=obs)

    def dfs(pending, executed, nodes):
        if deadline is not None and time.perf_counter() >= deadline:
            return {"ok": False, "status": "BUDGET", "reason": "time"}
        while True:
            win = runner.win_info()
            if win:
                return {"ok": win.get("winner") == viewer,
                        "status": "WIN_RAW", "route": list(root_prefix) +
                        list(executed)}
            if runner.ev.get("kind") != "prompt":
                return {"ok": False, "status": "ENGINE_END",
                        "reason": "engine_end"}
            if (runner.state.get("turn_count") != start_turn or
                    runner.state.get("turn_player") != start_player):
                return {"ok": False, "status": "TURN_CHANGED",
                        "reason": "turn_changed"}
            if stats["steps"] >= max_steps:
                return {"ok": False, "status": "LIMIT", "reason": "limit"}
            p = runner.prompt()
            legal, meta = runner.legal(p)
            if meta.get("blocked") or not legal:
                return {"ok": False, "status": "UNSUPPORTED",
                        "reason": "blocked_or_no_legal"}
            if p.get("player") != viewer:
                ch = policy_decline(runner, p, legal) or legal[0]
                entry, retry = _do(runner, ch, p)
                stats["steps"] += 1
                if retry:
                    return {"ok": False, "status": "RETRY",
                            "reason": "opp_retry"}
                executed.append(entry)
                continue
            obs = (F.public_observation_strict(runner.snapshot2(), viewer)
                   if information_mode == "public_info" else
                   runner.snapshot2())
            views, orig = legal, list(range(len(legal)))
            if information_mode == "public_info":
                _sp, views, orig = F.sanitize_prompt_legal(p, legal, viewer)
            if len(legal) == 1:
                cand = choose_candidates(ops, pending, p["name"], views, tier)
                consume = cand.get("op_id") if cand.get("kind") == "op" else None
                entry, retry = _do(runner, legal[orig[0]], p)
                stats["steps"] += 1
                stats["auto"] += 1
                if retry:
                    note_fail({"reason": "no_match", "wanted": {},
                               "prompt": p["name"], "legal":
                               [c["label"] for c in legal][:8]},
                              list(root_prefix) + executed, obs)
                    return {"ok": False, "status": "RETRY", "reason": "retry"}
                if consume is not None:
                    pending = remove_op(pending, consume)
                    stats["ops_consumed"] += 1
                executed.append(entry)
                continue
            cand = choose_candidates(ops, pending, p["name"], views, tier)
            if cand["kind"] == "auto":
                entry, retry = _do(runner, legal[orig[cand["choice"]]], p)
                stats["steps"] += 1
                stats["auto"] += 1
                if retry:
                    return {"ok": False, "status": "RETRY",
                            "reason": "auto_retry"}
                executed.append(entry)
                continue
            if cand["kind"] == "none":
                if tier == "T3" and pending:
                    skipped = False
                    while pending and _can_skip(ops[pending[0]], obs, viewer):
                        pending = pending[1:]
                        stats["skips"] += 1
                        skipped = True
                    if skipped:
                        continue
                div = {"reason": cand.get("reason", "no_match"),
                       "wanted": cand.get("wanted"), "prompt": p["name"],
                       "legal": [c["label"] for c in views][:8],
                       "op_id": pending[0] if pending else None}
                note_fail(div, list(root_prefix) + executed, obs)
                return {"ok": False, "status": "DIVERGED", "reason": div["reason"],
                        "divergence": div}
            choices = cand.get("choices") or []
            if not choices:
                return {"ok": False, "status": "DIVERGED",
                        "reason": "empty_choices"}
            if nodes >= max_nodes:
                return {"ok": False, "status": "BUDGET", "reason": "nodes"}
            stats["nodes"] = nodes + 1
            stats["decisions"] += 1
            saved = runner.save()
            best = None
            op_id = cand["op_id"]
            if cand["kind"] == "reorder":
                stats["reorders"] += 1
            for ci, item in enumerate(choices[:alt_cap]):
                if ci > 0:
                    runner.restore(saved)
                entry, retry = _do(runner, legal[orig[item[0]]], p)
                if retry:
                    continue
                if item[1] >= 2:
                    stats["substitutions"] += 1
                stats["ops_consumed"] += 1
                npending = remove_op(pending, op_id)
                res = dfs(npending, executed + [entry], nodes + 1)
                if res.get("ok"):
                    return res
                if best is None or res.get("_depth", 0) >= best.get("_depth", 0):
                    best = res
                    best["_depth"] = len(root_prefix) + len(executed) + 1
            runner.pop(saved)
            return best or {"ok": False, "status": "RETRY",
                            "reason": "all_retry"}

    try:
        res = dfs(list(pending0), [], 0)
        if res.get("ok"):
            route = res.get("route") or (list(root_prefix) + [])
            chk = _verify(spec, route, viewer, corpus)
            result = {"ok": bool(chk["ok"]), "status":
                      "WIN_CONFIRMED" if chk["ok"] else "WIN_UNVERIFIED",
                      "tier": tier, "verified": chk, "route": route,
                      "route_len": len(route)}
        else:
            result = {"ok": False, "status": res.get("status", "FAILED"),
                      "tier": tier, "reason": res.get("reason"),
                      "divergence": deepest.get("div")}
        result["executed_ops"] = stats["ops_consumed"]
        result["planned_ops"] = len(pending0)
        result["stats"] = dict(stats)
        result["deepest_prefix"] = deepest.get("prefix")
        result["deepest_prefix_len"] = len(deepest.get("prefix") or [])
        result["plan_id"] = plan.get("plan_id")
        result["tactic_id"] = plan.get("tactic_id")
        if not result["ok"] and deepest.get("div"):
            result["failure_class"] = _fail_class(
                deepest["div"], _obs_codes(obs0),
                _obs_codes(deepest.get("obs")), had_random[0])
        if not result["ok"] and repair_budget and repair_budget > 0:
            apply_repair(spec, result, deepest.get("prefix"), root_prefix,
                         viewer, corpus, repair_budget, repair_time)
        return result
    except Exception as exc:
        return error_result(plan, tier, t0, exc)
    finally:
        try:
            runner.close()
        except Exception:
            pass
        result["elapsed_sec"] = round(time.perf_counter() - t0, 3)
