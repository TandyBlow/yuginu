"""Public-information opponent policies applied to enumerated windows."""
from . import public_policy
from .window_apply import apply_window


def run_public(spec, windows, prefix, cache, cfg, root, corpus, max_outcomes,
               initial, replan_nodes, replan_time, evaluate_fn):
    results = {}
    for trigger in ("first_window", "first_own_chain"):
        def ev_window(w, label):
            key = (w["step"], label)
            ap = cache.get(key)
            if ap is None:
                ap = apply_window(spec, prefix, w, label, cfg, root,
                                  corpus=corpus, max_outcomes=max_outcomes)
                cache[key] = ap
            return ap.get("outcomes", ())
        pick = public_policy.online_public_policy(
            windows, ev_window, trigger=trigger)
        if not pick.get("acted"):
            results[trigger] = pick
            continue
        out = pick["outcome"]
        suffix = prefix[pick["window_step"] + 1:]
        ev = evaluate_fn(spec, out, suffix, cfg, root, corpus, initial,
                         replan_nodes, replan_time)
        results[trigger] = {
            "acted": True, "trigger": trigger,
            "window_step": pick["window_step"], "choice": pick["choice"],
            "public_score": pick["score"],
            "public_features": pick["public_features"],
            "result": (ev.get("replan") or {}).get("norm") if
            (ev.get("replan") or {}).get("ran") else ev.get("fixed"),
            "replan_status": (ev.get("replan") or {}).get("status"),
            "c_differs_from_b": ev.get("c_differs_from_b"),
            "outcome": {"kind": out.get("kind"), "prompt": out.get("prompt"),
                        "followthrough": out.get("followthrough")},
        }
    return results
