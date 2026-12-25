"""R25.6 audit part A: chain, handtrap ranking, single-search startup, bricks."""
import inspect
import random
from collections import Counter

from experiments.circular_v2.r256 import eval_sem as ES, eval_slots as ES2
from experiments.circular_v2.r256 import deckspace as DS, paths as P256
from experiments.circular_v2.r256 import pipeline as PL, search as SR, tactics as TA

from . import audit_helpers as AH
from . import audit_r256b as AB
from . import paths as P257

HANDTRAPS = (14558127, 23434538, 67750322, 84192580, 87988305, 88240999,
             73642296, 94145021, 97268402)


def _where(obj):
    try:
        fn = inspect.getsourcefile(obj)
        line = inspect.getsourcelines(obj)[1]
        rel = str(P256.ROOT) and str(__import__("pathlib").Path(fn).relative_to(
            P256.ROOT)).replace("\\", "/")
        return {"file": rel, "line": line}
    except Exception as exc:
        return {"error": type(exc).__name__ + ":" + str(exc)}


def exp_chain():
    return {
        "evaluate": _where(ES.evaluate if hasattr(ES, "evaluate") else
                           __import__("experiments.circular_v2.r256.evaluate",
                                      fromlist=["evaluate"]).evaluate),
        "is_startup": _where(ES2.is_startup),
        "build_classes": _where(ES2.build_classes),
        "active_tactics": _where(ES2.active_tactics),
        "alloc": _where(ES2.alloc),
        "card_sem": _where(ES.card_sem),
        "analytic": _where(ES.analytic),
        "metric_vec": _where(SR.metric_vec),
        "Search._score": _where(SR.Search._score),
        "Search._neighbors": _where(SR.Search._neighbors),
        "Search.climb": _where(SR.Search.climb),
        "priority_pool": _where(DS.priority_pool),
        "make_seed": _where(DS.make_seed),
        "category": _where(TA.category),
        "explain_deck": _where(__import__("experiments.circular_v2.r256.explain",
                                          fromlist=["explain_deck"]).explain_deck),
        "pipeline.build": _where(PL.build),
        "STARTUP_TAGS": list(ES2.STARTUP_TAGS),
    }


def exp_handtraps():
    pool, sem, tactics, rules = AH.load_small()
    groups = {"target": AH.target_ids(tactics)}
    rr, main, extra = AH.counts_from_run("exp_A_target_laplace")
    ranking, part, pos = AH.priority_positions(tactics, pool, sem)
    rows = {}
    for c in HANDTRAPS:
        s = sem.get(c) or {}
        rows[str(c)] = {"name": P256.name(c), "pos": pos.get(c),
                        "part": part.get(c), "hand_trap": s.get("hand_trap"),
                        "has_actions": s.get("has_actions"),
                        "negate": s.get("negate"), "removal": s.get("removal"),
                        "trigger_events": s.get("trigger_events"),
                        "move_ops": s.get("move_ops")}
    recips = AH.first_n_recipients(ranking, main, rules, 10)
    seed = DS.make_seed(pool, tactics, sem, rules, seed_tactics=None,
                        mode="tactic", rng=random.Random(256))
    a_traps = {str(c): n for c, n in main.items()
               if (sem.get(c) or {}).get("hand_trap")}
    base_r, base_v = AH.eval_counts(main, extra, tactics, sem, groups)
    alt = Counter(main)
    alt[87988305] = 0
    alt.pop(87988305, None)
    alt[88240999] = 0
    alt.pop(88240999, None)
    alt[14558127] = alt.get(14558127, 0) + 3
    alt[23434538] = alt.get(23434538, 0) + 1
    alt_r, alt_v = AH.eval_counts(alt, extra, tactics, sem, groups)
    ranked_keys = ("target", "startup", "handtrap", "robust", "routes", "caps",
                   "extra_used")
    return {
        "cards": rows,
        "A_handtrap_counts": a_traps,
        "A_seed_handtrap_counts": {str(c): n for c, n in seed["main"].items()
                                    if (sem.get(c) or {}).get("hand_trap")},
        "first10_recipients_non_capped": [[c, P256.name(c), pos.get(c)]
                                          for c in recips],
        "top_k": 10,
        "counterfactual_replace_87988305_88240999_by_14558127_23434538": {
            "base_vec": AH.vec_brief(base_v),
            "alt_vec": AH.vec_brief(alt_v),
            "ranked_keys_equal": all(abs(base_v[k] - alt_v[k]) < 1e-12
                                     for k in ranked_keys),
            "diff_keys": AH.diff_keys(base_r, alt_r),
        },
    }


def exp_single_search_startup():
    pool, sem, tactics, rules = AH.load_small()
    groups = {"target": AH.target_ids(tactics)}
    rr, main, extra = AH.counts_from_run("exp_A_target_laplace")
    base_r, base_v = AH.eval_counts(main, extra, tactics, sem, groups)
    pseudo = [t for t in tactics if t["category"] == "pseudo_one"]
    p = pseudo[0] if pseudo else {}
    orig = ES2.STARTUP_TAGS
    ES2.STARTUP_TAGS = tuple(x for x in orig if x != "search")
    try:
        r_nosearch, v_nosearch = AH.eval_counts(main, extra, tactics, sem, groups)
    finally:
        ES2.STARTUP_TAGS = orig
    no_pseudo = [t for t in tactics if t["id"] != p.get("id")]
    r_np, v_np = AH.eval_counts(main, extra, no_pseudo, sem, groups)
    return {
        "startup_tags": list(ES2.STARTUP_TAGS),
        "pseudo_one_tactics": [{"id": t["id"], "tags": t["tags"],
                                "steps": t["steps"], "E": t["E"]}
                               for t in pseudo],
        "A_startup": round(base_v["startup"], 6),
        "A_startup_category": base_r["A"]["startup_category"],
        "A_startup_without_search_tag": round(v_nosearch["startup"], 6),
        "A_startup_without_pseudo_tactic": round(v_np["startup"], 6),
        "search_only_contribution": round(base_v["startup"] -
                                          v_nosearch["startup"], 6),
        "A_prob_any_tactic": round(base_r["A"]["prob_any_tactic"], 6),
        "A_prob_no_tactic": round(base_r["A"]["prob_no_tactic"], 6),
    }


def exp_bricks():
    pool, sem, tactics, rules = AH.load_small()
    groups = {"target": AH.target_ids(tactics)}
    rr, main, extra = AH.counts_from_run("exp_A_target_laplace")
    base_r, base_v = AH.eval_counts(main, extra, tactics, sem, groups)
    unid = [(c, n, P256.name(c), sem[c].get("brick"), sem[c].get("unidentified"),
             sem[c].get("normal_summonable"))
            for c, n in main.items() if sem.get(c, {}).get("unidentified")]
    brick_cards = [(c, n, P256.name(c)) for c, n in main.items()
                   if sem.get(c, {}).get("brick")]
    return {
        "brick_rule": "hand_trap=False and has_actions=False and "
                      "normal_summonable=False and self_special=False",
        "A_brick_cards": brick_cards,
        "A_unidentified_cards": unid,
        "A_prob_any_brick": round(base_r["C"]["bricks"]["prob_any_brick"], 6),
        "A_prob_no_tactic": round(base_r["A"]["prob_no_tactic"], 6),
        "A_prob_no_full_but_compromise": round(
            base_r["C"]["prob_no_full_but_compromise"], 6),
        "A_prob_has_usable_card": round(base_r["E"]["compromise"]["prob_has_usable_card"], 6),
        "A_prob_has_any_action": round(base_r["E"]["compromise"]["prob_has_any_action"], 6),
        "note": "brick is a per-card semantic flag, not a hand-level reachability "
                "fact; handtrap cards are never brick even with no opponent event",
    }


def run_all(write=True):
    out = {"chain": exp_chain(), "handtraps": exp_handtraps(),
           "single_search_startup": exp_single_search_startup(),
           "bricks": exp_bricks(), "part_b": AB.run_all()}
    if write:
        P257.write_json(P257.OUT / "audit_r256.json", out)
    return out


if __name__ == "__main__":
    print(P257.write_json(P257.OUT / "audit_r256.json", run_all(write=False)))
