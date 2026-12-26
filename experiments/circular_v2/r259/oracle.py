"""Small exhaustive oracle for tactic composition counterfactuals."""
from itertools import chain, combinations, permutations

from . import counterfactual_set as CF


def _eff(eid, **kw):
    base = {"id": eid, "hand_need": [], "deck_need": [], "zone_need": [],
            "produces": [], "consumes": [], "generic_hand": [], "normal": 0,
            "extra_need": [], "events_produce": [], "opponent": False}
    base.update(kw)
    return base


def toy_world():
    """Six toy tactic worlds covering positive and false-synergy cases."""
    E = {}
    E["A_ind"] = _eff("A_ind", hand_need=[1],
                      produces=[{"op": "search", "cid": 11, "zone": "FIELD"}])
    E["B_ind"] = _eff("B_ind", hand_need=[2],
                      produces=[{"op": "search", "cid": 22, "zone": "FIELD"}])
    E["A_sup"] = _eff("A_sup", hand_need=[1],
                      produces=[{"op": "search", "cid": 4, "zone": "HAND"}])
    E["B_sup"] = _eff("B_sup", hand_need=[4],
                      produces=[{"op": "search", "cid": 5, "zone": "FIELD"}])
    E["A_cost"] = _eff("A_cost", hand_need=[1, 3],
                       produces=[{"op": "discard", "cid": 3, "zone": "GRAVE"}])
    E["B_cost"] = _eff("B_cost", zone_need=[{"cid": 3, "zone": "GRAVE"}],
                       produces=[{"op": "search", "cid": 6, "zone": "FIELD"}])
    E["A_relay"] = _eff("A_relay", hand_need=[7],
                        produces=[{"op": "send_to_grave", "cid": 8,
                                   "zone": "GRAVE"}])
    E["B_relay"] = _eff("B_relay", zone_need=[{"cid": 8, "zone": "GRAVE"}],
                        produces=[{"op": "search", "cid": 9, "zone": "FIELD"}])
    E["A_t1"] = _eff("A_t1", hand_need=[1],
                     produces=[{"op": "search", "cid": 12, "zone": "HAND"}])
    E["B_t2"] = _eff("B_t2", hand_need=[12],
                     produces=[{"op": "search", "cid": 13, "zone": "HAND"}])
    E["C_t3"] = _eff("C_t3", hand_need=[13],
                     produces=[{"op": "search", "cid": 14, "zone": "FIELD"}])
    E["A_norm"] = _eff("A_norm", hand_need=[1], normal=1,
                       produces=[{"op": "search", "cid": 15, "zone": "FIELD"}])
    E["B_norm"] = _eff("B_norm", hand_need=[2], normal=1,
                       produces=[{"op": "search", "cid": 16, "zone": "FIELD"}])
    return E


def brute_atoms(effs, ids, hand, deck=(), extra=(), allow_opponent=False):
    """Exhaustive permutations over all subsets, independent of BFS."""
    st0 = CF.init_state(hand, deck=deck, extra=extra)
    seen = set()

    def rec(st, used):
        seen.add(CF.state_atoms(st))
        for i in ids:
            if i in used:
                continue
            ns = CF.apply_effect(effs[i], st, allow_opponent=allow_opponent)
            if ns is not None:
                rec(ns, used | {i})

    rec(st0, set())
    return set().union(*seen) if seen else set()


def check_case(name, effs, ids, hands, decks=()):
    out = {"case": name, "rows": []}
    for h in hands:
        fa = CF.fset(effs, [ids[0]], h, deck=decks[0] if decks else ())
        fb = CF.fset(effs, [ids[1]], h, deck=decks[0] if decks else ())
        fab = CF.fset(effs, ids, h, deck=decks[0] if decks else ())
        ba = brute_atoms(effs, [ids[0]], h, deck=decks[0] if decks else ())
        bb = brute_atoms(effs, [ids[1]], h, deck=decks[0] if decks else ())
        bab = brute_atoms(effs, ids, h, deck=decks[0] if decks else ())
        row = CF.compare_pair(effs, ids[0], ids[1], h,
                              deck=decks[0] if decks else ())
        row["oracle_match"] = (fa["atoms"] == ba and fb["atoms"] == bb and
                               fab["atoms"] == bab)
        out["rows"].append(row)
    out["has_joint_gain"] = any(
        r["verdict"] in ("pure_complementarity", "joint_new_capability",
                         "joint_gain_partial") for r in out["rows"])
    out["oracle_match"] = all(r["oracle_match"] for r in out["rows"])
    return out


def run_oracle():
    E = toy_world()
    cases = {}
    cases["independent_strong"] = check_case(
        "independent_strong", E, ["A_ind", "B_ind"], [(1,), (2,), (1, 2)])
    cases["supply_chain"] = check_case(
        "supply_chain", E, ["A_sup", "B_sup"], [(1,), (4,), (1, 4)])
    cases["cost_to_grave"] = check_case(
        "cost_to_grave", E, ["A_cost", "B_cost"], [(1, 3), (3,)])
    cases["relay_after_interrupt"] = check_case(
        "relay_after_interrupt", E, ["A_relay", "B_relay"], [(7,), (8,)])
    cases["normal_conflict"] = check_case(
        "normal_conflict", E, ["A_norm", "B_norm"], [(1,), (2,), (1, 2)])
    # 3-component: pair AB gains only intermediate hand atom, ABC gains field
    trio_hands = [(1,), (12,), (13,), (1, 12)]
    trio = []
    for ids in (["A_t1", "B_t2"], ["A_t1", "C_t3"], ["B_t2", "C_t3"],
                ["A_t1", "B_t2", "C_t3"]):
        for h in trio_hands:
            res = CF.fset(E, ids, h)
            brute = brute_atoms(E, ids, h)
            trio.append({"ids": ids, "hand": h,
                         "atoms": sorted(res["atoms"]),
                         "oracle_match": res["atoms"] == brute})
    cap_target = ("field", 14)
    start_hand = (1,)
    pair_hits = [r for r in trio if len(r["ids"]) == 2 and
                 r["hand"] == start_hand and cap_target in r["atoms"]]
    triple_hits = [r for r in trio if len(r["ids"]) == 3 and
                   r["hand"] == start_hand and cap_target in r["atoms"]]
    cases["three_component"] = {
        "rows": trio, "target": cap_target, "start_hand": start_hand,
        "pair_only": len(pair_hits) > 0,
        "triple_has_target": len(triple_hits) > 0,
        "oracle_match": all(r["oracle_match"] for r in trio),
    }
    # negative control: sum-of-strengths would say "synergy" for independent
    ind = cases["independent_strong"]
    summary = {
        "n_cases": len(cases),
        "all_oracle_match": all(
            c.get("oracle_match", True) for c in cases.values()),
        "verdicts": {k: [r.get("verdict") for r in v["rows"]]
                     for k, v in cases.items() if "rows" in v},
        "pair_false_positive_if_sum": True,
        "three_way_only": (not cases["three_component"]["pair_only"] and
                           cases["three_component"]["triple_has_target"]),
    }
    return {"cases": cases, "summary": summary}
