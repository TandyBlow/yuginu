"""Independent acceptance batches: replan, windows, public controls."""
import time
from collections import Counter

from experiments.circular_v2.r258 import branch as BR
from experiments.circular_v2.r258 import branch_util as BU
from experiments.circular_v2.r258 import counterfactual as CF
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import opp_samples as OS, paths as P
from experiments.circular_v2.r258 import public_policy as PP, routes as RT
from experiments.circular_v2.r258.stats_util import mean_ci, wilson


def _deck_spec_inputs(deck_main, deck_extra, cid, env):
    hand = [int(cid)]
    rest = list(deck_main)
    try:
        rest.remove(int(cid))
    except ValueError:
        pass
    for c in rest:
        if len(hand) >= 5:
            break
        if c not in hand:
            hand.append(int(c))
    used = Counter(hand)
    rem = []
    for c in deck_main:
        if used.get(int(c), 0) > 0:
            used[int(c)] -= 1
        else:
            rem.append(int(c))
    extra = list(deck_extra) if deck_extra else list(U.our_extra(env))
    return hand, rem, extra


def replan_batch(deck_main, deck_extra, env, cid, n_samples=20, seed0=92000,
                 full_windows=0):
    t0 = time.perf_counter()
    samples = OS.natural_samples(env, n=n_samples, seed0=seed0)
    hand, rem, extra = _deck_spec_inputs(deck_main, deck_extra, cid, env)
    recs, windows_full = [], []
    for i, s in enumerate(samples):
        spec = OS.spec_for(s, hand, rem, extra)
        route = RT.drive_route(spec, watch_cids=[cid],
                               record_all_windows=True, collect_actions=True)
        hits = [w for w in route["windows"] if w.get("watch_hit_labels")]
        rec = {"seed": s["seed"], "windows": route["window_count"],
               "steps": route["steps"], "truncated": route["truncated"],
               "no_window": not hits, "offered": bool(hits)}
        if hits:
            w = hits[0]
            try:
                b = BR.execute_branch(spec, route["actions"],
                                      w["prefix_len"], card_cid=cid)
                if not b.get("ok"):
                    rec["error"] = b.get("reason")
                else:
                    cmp = CF.compare(route["final_state"], b, 0)
                    m = cmp["mechanism"]
                    ns = b.get("events_summary") or {}
                    self_player = int(spec.get("self_player", 0))
                    our_links = [l for l in (ns.get("links") or ())
                                 if l.get("controller") == self_player]
                    act_neg = any(l.get("classification") ==
                                  "activation_negated" for l in our_links)
                    eff_neg = any(l.get("classification") ==
                                  "effect_negated" for l in our_links)
                    resolved = (not act_neg and not eff_neg and any(
                        str(l.get("classification") or "").startswith("resolved")
                        for l in our_links))
                    interrupted = (b.get("fixed_route_status") ==
                                   "interrupted")
                    outcome = cmp["outcome"]
                    rec.update({
                        "window_step": w["step"], "prompt": w["prompt"],
                        "activation_attempted": True,
                        "activation_succeeded": not act_neg,
                        "effect_resolved": resolved,
                        "original_route_interrupted": interrupted,
                        "replan_status": b.get("replan_status"),
                        "recovered_after_replan": bool(
                            interrupted and b.get("replan_status") ==
                            "completed" and outcome not in
                            ("lost_output", "search_budget_exhausted")),
                        "outcome": outcome,
                        "same_endboard": cmp["same_endboard"],
                        "observed_lost": cmp["observed_lost"],
                        "observed_gained": cmp["observed_gained"],
                        "unknown_ratio": cmp["unknown_ratio"],
                        "our_draw_count": m["our_draw_count"],
                        "opp_field_delta": cmp["opponent_resources"]["field_delta"],
                        "opp_hand_delta": cmp["opponent_resources"]["hand_delta"],
                        "fixed_route_status": b.get("fixed_route_status"),
                    })
            except Exception as exc:
                rec["error"] = type(exc).__name__ + ":" + str(exc)
        recs.append(rec)
        if i < full_windows:
            windows_full.append({
                "seed": s["seed"], "opponent_hand": list(s["hand"]),
                "route_truncated": route["truncated"],
                "n_windows": route["window_count"],
                "windows": [{
                    "step": w["step"], "prompt": w["prompt"],
                    "legal_labels": w["legal_labels"],
                    "watch_hit_labels": w["watch_hit_labels"],
                    "active_labels": w["active_labels"],
                    "public": w["public"], "context": w["context"],
                    "prefix_len": w["prefix_len"]} for w in route["windows"]],
            })
    br = [r for r in recs if r.get("activation_attempted")]
    n = len(recs)
    out = {
        "schema": "r258_accept_replan_v1", "env": env, "cid": int(cid),
        "seed0": seed0, "n_samples": n, "denominator": n,
        "no_window": sum(1 for r in recs if r.get("no_window")),
        "engine_errors": sum(1 for r in recs if r.get("error")),
        "window_offered": len(br),
        "activation_attempted": len(br),
        "activation_succeeded": sum(1 for r in br
                                   if r.get("activation_succeeded")),
        "effect_resolved": sum(1 for r in br if r.get("effect_resolved")),
        "original_route_interrupted": sum(
            1 for r in br if r.get("original_route_interrupted")),
        "recovered_after_replan": sum(
            1 for r in br if r.get("recovered_after_replan")),
        "search_unknown_ratio_mean": (sum(r.get("unknown_ratio") or 0
                                          for r in br) / len(br)
                                      if br else None),
        "outcome_counts": dict(Counter(r.get("outcome") for r in br)),
        "opp_field_delta_ci": mean_ci([r.get("opp_field_delta")
                                       for r in br]),
        "opp_hand_delta_ci": mean_ci([r.get("opp_hand_delta") for r in br]),
        "our_draw_count_ci": mean_ci([r.get("our_draw_count") for r in br]),
        "records": recs, "windows_full": windows_full,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    for k in ("no_window", "activation_attempted", "activation_succeeded",
              "effect_resolved", "original_route_interrupted",
              "recovered_after_replan"):
        out[k + "_ci"] = wilson(out[k], n)
    return out


def public_control_batch(env, cid, n_samples=5, seed0=92000):
    samples = OS.natural_samples(env, n=n_samples + 1, seed0=seed0)
    hand = [int(cid)] + [U.NORMAL_FILLER] * 4
    out = []
    for i, s in enumerate(samples[:n_samples]):
        spec = OS.spec_for(s, hand,
                           U.our_deck(include_rescue=cid == 38339996),
                           U.our_extra(env))
        route = RT.drive_route(spec, watch_cids=[cid],
                               record_all_windows=True, collect_actions=True)
        hits = [w for w in route["windows"] if w.get("watch_hit_labels")]
        if not hits:
            out.append({"seed": s["seed"], "offered": False})
            continue
        w = hits[0]
        r = BU.open_at_window(spec, route["actions"], w["prefix_len"])
        try:
            snap = r.snapshot2()
            self_player = int(spec.get("self_player", 0))
            legal = [{"label": lab} for lab in w["legal_labels"]]
            alt = list(samples[(i + 1) % len(samples)]["hand"])
            ctl = PP.public_control(snap, self_player, w["prompt"], legal,
                                    alt, w["context"])
            ctl["seed"] = s["seed"]
            ctl["prompt"] = w["prompt"]
            out.append(ctl)
        finally:
            r.close()
    ctl_rows = [x for x in out if "public_digest_equal" in x]
    return {
        "schema": "r258_accept_public_v1", "env": env, "cid": int(cid),
        "n_samples": len(out), "n_offered": len(ctl_rows),
        "digest_equal": sum(1 for x in ctl_rows
                            if x["public_digest_equal"]),
        "p0_agree": sum(1 for x in ctl_rows if x["p0_agree"]),
        "p1_agree": sum(1 for x in ctl_rows if x["p1_agree"]),
        "p2_distinct_choice": sum(
            1 for x in ctl_rows
            if x.get("p2_choice") not in
            (x.get("p0_choice_1"), x.get("p1_choice_1"))),
        "records": out,
    }
