"""Extra F(S,H) helpers kept separate to respect the 200-line module limit."""
from itertools import combinations

from . import counterfactual_set as CF


def synergy_over_hands(effs, a_id, b_id, hands, deck=(), extra=(),
                       allow_opponent=False):
    rows = [CF.compare_pair(effs, a_id, b_id, h, deck=deck, extra=extra,
                            allow_opponent=allow_opponent) for h in hands]
    joint = [r for r in rows if r["verdict"] in
             ("pure_complementarity", "joint_new_capability",
              "joint_gain_partial")]
    best = min((r for r in joint), key=lambda r: (len(r["hand"]),
                                                  -len(r["new_payoff"]))) \
        if joint else None
    return {"rows": rows, "has_joint_gain": bool(joint), "best": best,
            "verdict": joint[0]["verdict"] if joint else
            (rows[0]["verdict"] if rows else "no_hand")}


def min_hand_for(effs, ids, atom, pool_cards, deck=(), extra=(),
                 max_size=3, allow_opponent=False):
    pool = [int(c) for c in pool_cards]
    for k in range(1, int(max_size) + 1):
        for h in combinations(pool, k):
            if atom in CF.fset(effs, ids, h, deck=deck, extra=extra,
                               allow_opponent=allow_opponent)["atoms"]:
                return list(h)
    return None
