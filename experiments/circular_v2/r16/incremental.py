"""Incremental route transfer, semantic replay and early-decision study."""
import time

from .battle_cases import make_spec, card
from .battle_scenarios import BE, turn2
from .lethal import find_lethal, verify_route
from .incremental_replay import semantic_replay, prefix_until_label

CHAOS_SOLDIER = 5405695
LUSTER = 11091375


def _base_spec(attackers, deck_cards=None):
    spec = make_spec(mzone=[card(c, 1, i) for i, c in enumerate(attackers)])
    if deck_cards is not None:
        spec["deck"] = list(deck_cards)
    return spec


def transfer_study():
    out = {"definitions": {
        "direct_replay": "full route prefix replayed by prompt hash on the "
                         "modified deck/state; win event re-verified",
        "semantic_replay": "replay by prompt hash, falling back to equal "
                           "action label at divergent public prompt",
        "local_replan": "find_lethal from the matched prefix at the first "
                        "divergence, with the modified state",
        "from_scratch": "find_lethal from the root of the modified state",
    }, "cases": {}}
    base = _base_spec([BE, BE, BE])
    prefix = turn2(base)
    t0 = time.perf_counter()
    base_res = find_lethal({"spec": base, "prefix": prefix}, player=1,
                           search_budget=20)
    out["base"] = {"status": base_res["status"],
                   "expansions": base_res["search"]["decision_expansions"],
                   "elapsed_sec": base_res["search"]["elapsed_sec"],
                   "route_len": len(base_res.get("route", []))}
    route = base_res.get("route", [])

    mod1 = dict(base)
    mod1["deck"] = [LUSTER] + base["deck"][1:]
    t0 = time.perf_counter()
    direct = verify_route(mod1, route, 1)
    semantic = semantic_replay(mod1, route, 1)
    out["cases"]["unused_deck_card_replaced"] = {
        "removed": base["deck"][0], "added": LUSTER,
        "direct_replay": direct.get("ok"), "direct_elapsed_sec":
        round(time.perf_counter() - t0, 4),
        "direct_events": len(direct.get("events", [])),
        "semantic_replay": semantic["ok"],
        "semantic_fallback_matches": semantic["semantic_matches"],
        "from_scratch_status": base_res["status"],
        "savings_note": "full route replay avoided new search nodes",
    }

    mod2 = _base_spec([BE, BE, CHAOS_SOLDIER])
    mod2["deck"] = list(base["deck"])
    t0 = time.perf_counter()
    direct2 = verify_route(mod2, route, 1)
    semantic2 = semantic_replay(mod2, route, 1)
    kept, failed_at = prefix_until_label(mod2, route, 1)
    t_kept = time.perf_counter()
    local = find_lethal({"spec": mod2, "prefix": kept}, player=1,
                        search_budget=20)
    local_sec = round(time.perf_counter() - t_kept, 4)
    t_scratch = time.perf_counter()
    scratch = find_lethal(mod2, player=1, prefix=prefix, search_budget=20)
    scratch_sec = round(time.perf_counter() - t_scratch, 4)
    out["cases"]["attacker_code_replaced_same_atk"] = {
        "removed": BE, "added": CHAOS_SOLDIER,
        "direct_replay": direct2.get("ok"),
        "direct_reason": direct2.get("reason"),
        "semantic_replay": semantic2["ok"],
        "semantic_divergence": semantic2.get("divergence"),
        "local_replan_divergence": failed_at,
        "local_replan_prefix_len": len(kept),
        "local_replan_status": local["status"],
        "local_replan_expansions": local["search"]["decision_expansions"],
        "local_replan_sec": local_sec,
        "from_scratch_status": scratch["status"],
        "from_scratch_expansions": scratch["search"]["decision_expansions"],
        "from_scratch_sec": scratch_sec,
        "node_savings": (
            scratch["search"]["decision_expansions"]
            - local["search"]["decision_expansions"]),
        "time_savings_sec": round(scratch_sec - local_sec, 4),
    }

    mod3 = make_spec(mzone=[card(BE, 1, 0), card(BE, 1, 1)])
    mod3["deck"] = list(base["deck"])
    direct3 = verify_route(mod3, route, 1)
    semantic3 = semantic_replay(mod3, route, 1)
    scratch3 = find_lethal(mod3, player=1, prefix=prefix, search_budget=80)
    naive_key_base = ("turn", 2, "lp", tuple(base_res["conditions"]
                                             ["root_snapshot"]["lp"]))
    out["cases"]["attacker_removed_no_lethal"] = {
        "removed": BE, "added": None,
        "direct_replay": direct3.get("ok"),
        "semantic_replay": semantic3["ok"],
        "from_scratch_status": scratch3["status"],
        "from_scratch_expansions": scratch3["search"]["decision_expansions"],
        "wrong_state_reuse_counterexample": {
            "naive_cache_key": list(naive_key_base),
            "base_cached_status": base_res["status"],
            "modified_actual_status": scratch3["status"],
            "why_wrong": "same turn/LP key hides changed field composition "
                         "and ATK total",
        },
    }
    return out


def coverage_study():
    base = _base_spec([BE, BE, BE])
    prefix = turn2(base)
    ref = find_lethal({"spec": base, "prefix": prefix}, player=1,
                      search_budget=40)
    ref_budget = ref["search"]["decision_expansions"]
    rows = []
    for pct in (1.0, 0.5, 0.2, 0.1, 0.05, 0.01):
        budget = max(1, int(round(ref_budget * pct)))
        t0 = time.perf_counter()
        res = find_lethal({"spec": base, "prefix": prefix}, player=1,
                          search_budget=budget)
        rows.append({
            "budget_pct": pct, "budget": budget,
            "status": res["status"],
            "matches_reference_status": res["status"] == ref["status"],
            "expansions": res["search"]["decision_expansions"],
            "elapsed_sec": round(time.perf_counter() - t0, 4),
        })
    return {
        "reference": {"status": ref["status"], "reference_budget":
                      ref_budget, "exhaustive":
                      ref.get("conditions", {}).get("exhaustive"),
                      "truth_basis": "complete exhaustive search found a "
                                     "replay-verified lethal route"},
        "verifiable_range": [1, ref_budget],
        "rows": rows,
        "note": "For an unresolved low budget, status must be BUDGET_EXHAUSTED "
                "not PROVEN_NO_LETHAL; a found route is not a win rate.",
    }
