"""Select and analyze representative Round-3 lines."""
from .card_advantage import visible_ca
from .trace_ca import trace_prefix, stable_peak_vs_unstable
from .rollout import rollout_prefix
from .horizon import potential_from_prefix
from ..diff_test import differential
from ..card_data import FACT


def _ca(t):
    return visible_ca(t["snapshot"])["value"]


def find_reps(raw_terminals):
    valid = [t for t in raw_terminals
             if t.get("snapshot") and t.get("features") and t.get("prefix")]
    fulls = [t for t in valid
             if FACT in (t["features"].get("szone_codes") or ())
             and t["features"].get("draw_count", 0) > 0]
    if not fulls:
        fulls = [t for t in valid
                 if FACT in (t["features"].get("hand_codes") or ())]
    full = max(fulls, key=lambda t: (_ca(t), t.get("prefix_len", 0))) if fulls else None
    out = {}
    if full is not None:
        out["full_endboard"] = full["prefix"]
        idx = None
        for i, ent in enumerate(full["prefix"]):
            if ent.get("pt") == "SELECT_CARD" and "c87804365" in ent.get("label", ""):
                idx = i
                break
        if idx is not None:
            out["search_superfactorial_stop"] = full["prefix"][:idx + 1]
    opps = [t for t in valid
            if t.get("snapshot", {}).get("turn_count", 0) >= 2
            and any(a[0] == FACT for a in (t["features"].get("activated") or ()))]
    if opps:
        opp = min(opps, key=lambda t: (t.get("prefix_len", 10**9), -_ca(t)))
        out["superfactorial_opponent_turn"] = opp["prefix"]
    return out


def _compact_trace(tr):
    initial = tr["initial_ca"]["value"]
    rows = [{
        "step": r["step"], "prompt": r["prompt"], "choice": r["choice"],
        "stable": r["stable"], "rank": r["rank"], "rank_name": r["rank_name"],
        "ca": r["ca"], "delta_value": r["ca"]["value"] - initial,
    } for r in tr["steps"]]
    return {
        "initial_ca": tr["initial_ca"], "final_ca": tr["final_ca"],
        "final_prompt": tr["final_prompt"], "rows": rows,
        "peak": stable_peak_vs_unstable(tr),
    }


def _compact_diff(d):
    return {
        "equal": d["equal"], "steps_compared": d["steps_compared"],
        "first_diff": d["first_diff"],
        "digest_lua": d["digest_lua"], "digest_v2": d["digest_v2"],
        "lua_fallbacks": d["lua"]["fallbacks"],
        "v2_fallbacks": d["v2"]["fallbacks"],
    }


def analyze_prefix(spec, prefix, root, potentials=None, max_turns=3):
    tr = trace_prefix(spec, prefix, root=root)
    diff = differential(spec, prefix, root=root)
    roll = rollout_prefix(spec, prefix, root=root, max_turns=max_turns)
    data = {
        "prefix_len": len(prefix),
        "trace": _compact_trace(tr),
        "differential": _compact_diff(diff),
        "rollout": {
            "checkpoints": roll["checkpoints"],
            "stable_peak": roll["stable_peak"],
            "final_ca": roll["final_ca"],
            "final_prompt": roll["final_prompt"],
            "steps": len(roll["steps"]),
        },
        "potentials": [],
    }
    for cfg in potentials or ():
        p = potential_from_prefix(spec, prefix, budget=cfg.get("budget", 400),
                                  timeout=cfg.get("timeout", 90.0),
                                  order=cfg.get("order", "rotate"),
                                  root=root, max_turn=cfg.get("max_turn", 2))
        data["potentials"].append({
            "config": cfg, "start_ca": p["start_ca"]["value"],
            "horizons": p["horizons"],
            "search": {
                "nodes": p["search"]["nodes"], "budget": p["search"]["budget"],
                "stable_peak": p["search"]["stable_peak"],
                "boards": p["search"]["boards"],
                "label": p["search"]["label"],
            },
            "rollout_settled": {
                k: v["value"] for k, v in p["rollout_settled"].items()
            },
            "rollout_final_prompt": p["rollout_final_prompt"],
        })
    return data
