"""Controlled hidden-information study on identical public traces."""
from . import public_policy, specs
from .hidden_lockstep import lockstep_to_window
from .interference_core import evaluate_interference_route, result_key


def build_hidden_pair(deck, starter, shared, hidden_a, hidden_b, opp_deck,
                      opp_hand, seed=7001):
    main = list(deck["main"])
    hand_a = [starter] + list(shared) + [hidden_a]
    hand_b = [starter] + list(shared) + [hidden_b]
    common = list(main)
    for c in [starter] + list(shared) + [hidden_a, hidden_b]:
        if c in common:
            common.remove(c)
    spec_a = specs.make_spec(hand_a, common + [hidden_b], list(deck["extra"]),
                             opp_deck=opp_deck, opp_hand=opp_hand, seed=seed,
                             name="hidden_a")
    spec_b = specs.make_spec(hand_b, common + [hidden_a], list(deck["extra"]),
                             opp_deck=opp_deck, opp_hand=opp_hand, seed=seed + 1,
                             name="hidden_b")
    return spec_a, spec_b


def hidden_lockstep_study(deck_name, deck, starter, shared, hidden_a, hidden_b,
                          opp_deck, opp_hand, root, corpus, cfg, replan_nodes=8,
                          replan_time=8.0):
    spec_a, spec_b = build_hidden_pair(
        deck, starter, shared, hidden_a, hidden_b, opp_deck, opp_hand)
    lk = lockstep_to_window(spec_a, spec_b, cfg, root, corpus, starter)
    public_features_equal = False
    if lk.get("ok"):
        public_features_equal = (
            public_policy.public_features(lk["snap_a"], viewer=1) ==
            public_policy.public_features(lk["snap_b"], viewer=1))
    out = {"deck": deck_name, "starter": starter, "shared": list(shared),
           "hidden_pair": [hidden_a, hidden_b],
           "lockstep": {k: v for k, v in lk.items()
                        if k not in ("prefix_a", "prefix_b", "snap_a", "snap_b")}}
    out["lockstep"]["public_features_equal"] = public_features_equal
    if not lk.get("ok"):
        return out
    evals = {}
    for tag, spec, prefix in (("a", spec_a, lk["prefix_a"]),
                              ("b", spec_b, lk["prefix_b"])):
        ev = evaluate_interference_route(
            spec, prefix, cfg, root, corpus=corpus, max_windows=1,
            max_options=2, replan_nodes=replan_nodes, replan_time=replan_time)
        pub = ev.get("public") or {}
        fi = ev.get("full_info") or {}
        evals[tag] = {
            "window_steps": [w["step"] for w in ev["windows"]],
            "rows": len(ev["rows"]),
            "active_options": [w["active_choices"] for w in ev["windows"]],
            "public": {t: {"acted": p.get("acted"),
                           "step": p.get("window_step"),
                           "choice": p.get("choice"),
                           "result_key": result_key(p.get("result")),
                           "result_criteria": (p.get("result") or {}).get(
                               "criteria"),
                           "replan_status": p.get("replan_status")}
                       for t, p in pub.items()},
            "full_info": {"step": fi.get("window_step"), "choice": fi.get("choice"),
                          "result_key": fi.get("result_key"),
                          "replan_status": (fi.get("row") or {}).get(
                              "replan", {}).get("status")},
        }
    out["variants"] = evals
    out["public_choices_identical"] = evals["a"]["public"] == evals["b"]["public"]
    out["public_choice_labels_same"] = all(
        (evals["a"]["public"].get(t, {}).get("acted"),
         evals["a"]["public"].get(t, {}).get("choice")) ==
        (evals["b"]["public"].get(t, {}).get("acted"),
         evals["b"]["public"].get(t, {}).get("choice"))
        for t in ("first_window", "first_own_chain"))
    out["public_outcomes_identical"] = evals["a"]["public"] == evals["b"]["public"]
    out["full_info_choices_same"] = (
        evals["a"]["full_info"]["choice"] == evals["b"]["full_info"]["choice"])
    out["full_info_result_keys"] = [evals["a"]["full_info"]["result_key"],
                                    evals["b"]["full_info"]["result_key"]]
    return out
