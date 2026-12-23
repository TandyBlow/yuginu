"""Instrumentation of R12 solve_effect/solve_goal for the R13 diagnosis."""
import time

from ..r12 import retrieve_engine, retrieve_solve, retrieve_target
from ..r12 import retrieve_base as B
from ..r12.retrieve_engine import Retriever

TARGET = 36458063
KNOWN = [36458063, 41420027, 31036355, 14087893, 79473793, 29762407,
         47297616, 65240384]
FROZEN = {
    "max_options": 24, "max_providers": 120, "max_cards": 40,
    "max_expansions": 30000, "time_limit": 180.0, "max_combo": 16,
    "keep_child_options": 8, "max_transform": 60,
}


def _opt_brief(o):
    p = o.get("provider") or {}
    tr = o.get("transform") or {}
    m = o.get("metrics") or {}
    notes = list(m.get("notes") or ())
    return {
        "status": o.get("status"), "satisfied": o.get("satisfied", True),
        "assumption": o.get("assumption"),
        "provider_card": p.get("card_id"),
        "provider_effect": p.get("effect_id"),
        "provider_kind": (p.get("provision") or {}).get("kind"),
        "provider_event": (p.get("provision") or {}).get("event"),
        "transform_card": tr.get("card_id"),
        "transform_effect": tr.get("effect_id"),
        "transform_op": tr.get("op"), "depth": o.get("depth"),
        "unverified": [n for n in notes
                       if str(n).startswith("unverified_predicate")],
        "notes": [n for n in notes
                  if not str(n).startswith("unverified_predicate")][:8],
        "hand_cards": len(m.get("hand_cards") or ()),
        "normal_summons": int(m.get("normal_summons") or 0),
        "special_summons": int(m.get("special_summons") or 0),
        "tributes": int(m.get("tributes") or 0),
        "turns": int(m.get("turns") or 1),
        "opp_flags": [k for k in (
            "opponent_deck_dep", "opponent_specific_resource",
            "opponent_action", "opponent_choice") if m.get(k)],
    }


def run_instrumented_baseline(depth=3):
    trace = {"calls": [], "picks": []}
    state = {"depth": 0, "active": None, "ranks": {}}
    orig_sg = Retriever.solve_goal
    orig_pick = retrieve_solve._pick_options
    orig_rank = retrieve_engine._rank_option

    def rank_wrap(o):
        key = orig_rank(o)
        if state["active"] is not None and state["depth"] == 1:
            state["ranks"].setdefault(state["active"], []).append((o, key))
        return key

    def sg_wrap(self, goal, *args, **kw):
        def arg(i, name, default):
            return kw[name] if name in kw else (
                args[i - 1] if len(args) >= i else default)
        dl = arg(2, "depth_left", 1)
        owner = arg(3, "owner_card", None)
        ad = arg(4, "abs_depth", 0)
        top = ad == 0 and owner is not None and int(owner) == TARGET
        root_ev = (top and goal.get("kind") in ("event", "event_any")
                   and dl == depth)
        gk = B.goal_key(goal)
        if root_ev:
            state["active"] = gk
            state["ranks"].setdefault(gk, [])
        state["depth"] += 1
        try:
            res = orig_sg(self, goal, *args, **kw)
        finally:
            state["depth"] -= 1
            if state["depth"] == 0:
                state["active"] = None
        if top:
            trace["calls"].append({
                "goal_key": res.get("goal_key") or gk,
                "kind": goal.get("kind"), "res": res,
                "rank_entries": state["ranks"].get(gk) if root_ev else None})
        return res

    def pick_wrap(opts, per):
        picked = orig_pick(opts, per)
        trace["picks"].append({"per": per, "n_opts": len(opts),
                               "picked": list(picked)})
        return picked

    retrieve_engine._rank_option = rank_wrap
    Retriever.solve_goal = sg_wrap
    retrieve_solve._pick_options = pick_wrap
    t0 = time.perf_counter()
    try:
        res = retrieve_target.discover(TARGET, depth=depth,
                                       ret_kwargs=dict(FROZEN))
    finally:
        retrieve_engine._rank_option = orig_rank
        Retriever.solve_goal = orig_sg
        retrieve_solve._pick_options = orig_pick
    elapsed = time.perf_counter() - t0
    from .diagnose_ablate import summarize_result
    summary = summarize_result(res, elapsed)
    calls, picks = trace["calls"], trace["picks"]
    effect_traces, pos = [], 0
    for eff in res.get("effects") or []:
        goals = []
        for gi in eff.get("goal_info") or []:
            if pos >= len(calls):
                break
            c = calls[pos]
            pick = picks[pos] if pos < len(picks) else {}
            kept = c["res"].get("options") or []
            kept_ids = {id(o) for o in kept}
            ranks = c.get("rank_entries") or []
            items = sorted(ranks, key=lambda ok: ok[1]) if ranks else []
            id_idx = {id(o): i for i, (o, _) in enumerate(items)}
            id_key = {id(o): list(k) for o, k in items}
            known_pos = {}
            for cid in KNOWN:
                hits = []
                for idx, (o, key) in enumerate(items):
                    p = o.get("provider") or {}
                    tr = o.get("transform") or {}
                    if p.get("card_id") == cid or \
                            tr.get("card_id") == cid:
                        h = _opt_brief(o)
                        h.update({"rank_index": idx,
                                  "kept": id(o) in kept_ids,
                                  "rank_key": list(key)})
                        hits.append(h)
                if hits:
                    known_pos[str(cid)] = {"total_hits": len(hits),
                                           "hits": hits[:25]}
            top = []
            for idx, (o, key) in enumerate(items[:12]):
                b = _opt_brief(o)
                b.update({"rank_index": idx, "kept": id(o) in kept_ids,
                          "rank_key": list(key)})
                top.append(b)
            picked = []
            for o in pick.get("picked") or []:
                b = _opt_brief(o)
                b["rank_index"] = id_idx.get(id(o))
                if id(o) in id_key:
                    b["rank_key"] = id_key[id(o)]
                b["kept_index"] = next(
                    (i for i, k in enumerate(kept) if k is o), None)
                picked.append(b)
            goals.append({
                "goal_key": gi.get("goal_key"), "goal": gi.get("goal"),
                "n_options_reported": gi.get("n_options"),
                "reason": gi.get("reason"),
                "n_raw": c["res"].get("n_raw"),
                "n_dropped_max_options": c["res"].get("n_dropped"),
                "n_uniq_before_truncation": len(items) if ranks else None,
                "n_kept_after_max_options": len(kept),
                "per_goal": pick.get("per"),
                "n_opts_passed_pick": pick.get("n_opts"),
                "picked": picked, "known_positions": known_pos,
                "top_ranked": top,
                "kept_order": [_opt_brief(o) for o in kept[:12]],
            })
            pos += 1
        effect_traces.append({"effect_id": eff.get("effect_id"),
                              "goals": goals})
    return {"summary": summary, "effect_traces": effect_traces}
