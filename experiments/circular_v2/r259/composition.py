"""Pairwise/setwise tactic composition search with F(S,H) and engine checks."""
from itertools import combinations

from . import composition_rel as CR, counterfactual_set as CF, joint as JT


def _hands_for(ea, eb, limit=8):
    ha, hb = list(ea["hand_need"]), list(eb["hand_need"])
    raw = [tuple(ha), tuple(hb), tuple(sorted(set(ha) | set(hb)))]
    extra_cards = [p["cid"] for p in ea["produces"] + eb["produces"]
                   if p.get("cid") is not None and p.get("zone") == "HAND"]
    for c in extra_cards:
        raw.append((c,))
    out, seen = [], set()
    for h in raw:
        h = tuple(sorted(set(h)))
        if not h or len(h) > 5 or h in seen:
            continue
        seen.add(h)
        out.append(h)
        if len(out) >= limit:
            break
    return out


VERDICT_RANK = {"pure_complementarity": 5, "joint_new_capability": 4,
                "joint_gain_partial": 3, "coexistence_only": 2,
                "independent_strong": 1, "no_gain": 0}


def evaluate_pair(ea, eb, deck=None, extra=None):
    hands = _hands_for(ea, eb)
    effs = {ea["id"]: ea, eb["id"]: eb}
    rows = [CF.compare_pair(effs, ea["id"], eb["id"], h,
                            deck=deck or (), extra=extra or ())
            for h in hands]
    best = max(rows, key=lambda r: (VERDICT_RANK.get(r["verdict"], 0),
                                    len(r["new_payoff"]),
                                    -len(r["hand"]))) if rows else None
    return {"rows": rows, "best": best,
            "verdict": best["verdict"] if best else "no_hand",
            "has_joint_gain": bool(best and VERDICT_RANK[best["verdict"]] >= 3)}


def find_compositions(tactics, index=None, max_pairs=400, do_f=True):
    """Classify relations A-L and F-verdicts over tactic pairs."""
    effs = {t["id"]: CR.tactic_effect(t, index=index) for t in tactics}
    ids = [t["id"] for t in tactics]
    deck = set(index.main) if index is not None else set()
    extra = set(index.extra) if index is not None else set()
    out, n = [], 0
    for a, b in combinations(ids, 2):
        if n >= max_pairs:
            break
        n += 1
        ab = CR.relations(effs[a], effs[b], index=index)
        ba = CR.relations(effs[b], effs[a], index=index)
        kinds = sorted({r["kind"] for r in ab + ba})
        f = evaluate_pair(effs[a], effs[b], deck=deck, extra=extra) \
            if do_f else None
        link_kinds = [k for k in kinds if k in (
            "A_supply", "B_cost_use", "C_event", "E_route_switch",
            "F_dead_card", "H_negative", "K_relay", "I_shared_extra")]
        out.append({"a": a, "b": b, "kinds": kinds,
                    "A_to_B": ab, "B_to_A": ba,
                    "fset": f,
                    "priority": (1 if (f and f["has_joint_gain"]) else 0,
                                 len(link_kinds),
                                 len([k for k in kinds if
                                      k not in ("G_lock_ok",)]))})
    out.sort(key=lambda r: (-r["priority"][0], -r["priority"][1],
                            -r["priority"][2], r["a"], r["b"]))
    return {"n_pairs": n, "pairs": out, "effs": effs}


def verify_compositions(tactics, index, pairs=None, max_verify=20,
                        seed=7, counterfactual=True):
    """Engine-verify the highest-priority composed pairs."""
    by_id = {t["id"]: t for t in tactics}
    if pairs is None:
        pairs = find_compositions(tactics, index=index)["pairs"]
    picked = [p for p in pairs if p["kinds"] != ["G_lock_ok"]]
    verified, failed, skipped = [], [], []
    tested = 0
    for p in picked:
        if tested >= int(max_verify):
            break
        ta, tb = by_id.get(p["a"]), by_id.get(p["b"])
        if ta is None or tb is None:
            continue
        res = JT.verify_pair(ta, tb, seed=seed, counterfactual=counterfactual,
                             index=index)
        if not res["ok"] and res["attempts"] and all(
                a.get("kind") == "hopt_conflict" for a in res["attempts"]):
            skipped.append({"a": p["a"], "b": p["b"], "kinds": p["kinds"],
                            "reason": "hopt_conflict"})
            continue
        tested += 1
        rec = {"a": p["a"], "b": p["b"], "kinds": p["kinds"],
               "fset_verdict": (p.get("fset") or {}).get("verdict"),
               "ok": res["ok"], "attempts": res.get("attempts")}
        if res["ok"]:
            rec.update({"kind": res["kind"], "order": res["order"],
                        "hand": res["hand"], "evidence": res["evidence"],
                        "counterfactual": res["counterfactual"],
                        "checks": res.get("checks"),
                        "req_main": res["req_main"],
                        "req_extra": res["req_extra"]})
            verified.append(rec)
        else:
            failed.append(rec)
    return {"n_pairs": len(pairs), "verified": verified, "failed": failed,
            "skipped": skipped}


def find_triples(tactics, effs, index, limit_tactics=18, max_triples=600,
                 deck=None, extra=None):
    """L: find 3-tactic capabilities absent from every pair (F-engine)."""
    ids = [t["id"] for t in tactics][:int(limit_tactics)]
    deck = deck if deck is not None else set(index.main)
    extra = extra if extra is not None else set(index.extra)
    out = []
    n = 0
    for a, b, c in combinations(ids, 3):
        if n >= max_triples:
            break
        n += 1
        hands = []
        for t_id in (a, b, c):
            h = tuple(sorted(effs[t_id]["hand_need"]))
            if h:
                hands.append(h)
        if not hands:
            continue
        hand = max(hands, key=len)
        if len(hand) > 5:
            continue
        pair_atoms, pair_pay = set(), set()
        for x, y in ((a, b), (a, c), (b, c)):
            f = CF.fset(effs, [x, y], hand, deck=deck, extra=extra)
            pair_atoms |= f["atoms"]
            pair_pay |= f["payoff_atoms"]
        ft = CF.fset(effs, [a, b, c], hand, deck=deck, extra=extra)
        new_pay = ft["payoff_atoms"] - pair_pay
        if new_pay:
            out.append({"triple": [a, b, c], "hand": list(hand),
                        "new_payoff": sorted(new_pay),
                        "n_new": len(new_pay),
                        "atoms": sorted(ft["payoff_atoms"])})
    out.sort(key=lambda r: -r["n_new"])
    return {"n_triples_checked": n, "triples": out}
