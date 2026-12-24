"""Public entry point for finite-horizon real-engine interval evaluation."""
import time

from ..native_protocol import UnsupportedMessage
from .horizon_ctx import HorizonContext
from .horizon_core import _eval
from .horizon_math import unknown, bounds_for_report
from .lethal_input import _extract
from .state_hash import summary2


def evaluate_horizon(spec, prefix=(), player=None, horizon_turns=1,
                     budget_nodes=100, self_rule="max", opp_rule="min",
                     information_mode="perfect_info", mode="v2", corpus=None,
                     max_prompts=300, max_depth=200, script_source=None,
                     cutoff_turn=None):
    t0 = time.perf_counter()
    if self_rule not in ("max", "min", "greedy") or opp_rule not in (
            "max", "min", "greedy"):
        raise ValueError("self_rule/opp_rule must be max, min or greedy")
    spec, player, prefix = _extract({"spec": spec, "prefix": prefix},
                                    player, list(prefix))
    prefix = [dict(e) for e in prefix]
    ctx0 = HorizonContext(spec, player, 0, budget_nodes, self_rule, opp_rule,
                          information_mode, mode, corpus, script_source,
                          max_prompts, max_depth)
    runner = None
    try:
        runner = ctx0.make(prefix)
        start_turn = runner.state["turn_count"]
        cutoff = (start_turn + horizon_turns - 1 if cutoff_turn is None
                  else int(cutoff_turn))
        ctx0.cutoff_turn = cutoff
        root = runner.snapshot2()
        root_summary = summary2(root)
        res = _eval(runner, ctx0, prefix, set(), 0)
        runner = None
    except UnsupportedMessage as exc:
        ctx0.unsupported = {"reason": str(exc)}
        res, root_summary, start_turn, cutoff = unknown(), None, None, None
    except Exception as exc:
        ctx0.error = f"{type(exc).__name__}: {exc}"
        res, root_summary, start_turn, cutoff = unknown(), None, None, None
    finally:
        if runner is not None:
            runner.close()
    out = bounds_for_report(res)
    out.update({
        "player": player, "horizon_T": horizon_turns,
        "start_turn": start_turn, "cutoff_turn": cutoff,
        "self_rule": self_rule, "opp_rule": opp_rule,
        "information_mode": information_mode,
        "root_snapshot": root_summary,
        "stats": {"budget_initial": budget_nodes,
                  "budget_remaining": ctx0.budget[0],
                  "expansions": ctx0.expansions, "steps": ctx0.steps,
                  "terminals": ctx0.terminals, "unknown_leafs": ctx0.unknowns,
                  "memo_hits": ctx0.memo_hits, "memo_size": len(ctx0.memo),
                  "unsupported": ctx0.unsupported, "error": ctx0.error,
                  "elapsed_sec": round(time.perf_counter() - t0, 4)},
    })
    if out["complete"] and out["dist"] is not None:
        out["win_by_T"] = out["dist"]["win"]
        out["loss_by_T"] = out["dist"]["loss"]
        out["draw_by_T"] = out["dist"]["draw"]
        out["continue_at_T"] = out["dist"]["continue"]
        out["search_unknown"] = 0.0
        out["future_win_interval"] = [
            out["dist"]["win"],
            min(1.0, out["dist"]["win"] + out["dist"]["continue"])]
    else:
        out["win_by_T"] = None
        out["loss_by_T"] = None
        out["draw_by_T"] = None
        out["continue_at_T"] = None
        out["search_unknown"] = res["unknown_U"]
        out["future_win_interval"] = [
            out["win"][0], min(1.0, out["win"][1] + res["unknown_U"])]
    return out
