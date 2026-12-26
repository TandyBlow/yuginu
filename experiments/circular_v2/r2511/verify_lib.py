"""Worker helpers for R25.11 engine acceptance sampling."""
import hashlib
import math
import time

import numpy as np

from experiments.circular_v2.r2511 import constants as K


def _pool():
    from experiments.circular_v2.r2511 import routes as R
    return R._fresh_pool()


def build_deck(pool, vec, fillers):
    from experiments.circular_v2.r25102 import decks as DK
    counts = {int(c): int(x) for c, x in zip(K.COMPONENTS, vec) if x > 0}
    return DK.build_component_deck(pool, counts=counts,
                                   extra=list(K.EXTRA_FIXED), size=40,
                                   fillers=fillers)


def select_decks(PU, PL, vecs, keys):
    out = []
    seen = set()

    def add(name, row):
        key = tuple(int(x) for x in vecs[row])
        if key in seen:
            return
        seen.add(key)
        out.append({"name": name, "row": int(row),
                    "vec": list(key), "slots": int(vecs[row].sum())})

    ex = keys.index("expand") if "expand" in keys else None
    if ex is not None:
        mask = PU[:, ex] >= 0.9
        if mask.any():
            slots = vecs[mask].sum(axis=1)
            sel = np.where(mask)[0][np.argsort(slots)][:1]
            add("low_slot_high_expand", int(sel[0]))
    cov = (PU >= .5).sum(axis=1)
    add("high_coverage", int(np.argmax(cov)))
    term = (PL > 0).sum(axis=1)
    add("high_terminal_L", int(np.argmax(term)))
    if "normal_unused" in keys:
        g = keys.index("normal_unused")
        cand = np.where((PU[:, ex] >= .5) if ex is not None else
                        np.ones(len(PU), dtype=bool))[0]
        if len(cand):
            add("normal_preserve", int(cand[np.argmax(PU[cand, g])]))
    for key in ("negate:effect", "grave:bounce", "removal:destroy"):
        ks = [i for i, k in enumerate(keys) if key in k and
              k.startswith("reach:")]
        if ks:
            add("anti_" + key.replace(":", "_"), int(np.argmax(PU[:, ks[0]])))
            break
    add("negative_control_zero", int(np.where(
        vecs.sum(axis=1) == 0)[0][0]))
    for name, seed in (("random_a", 111), ("random_b", 222)):
        rng = np.random.default_rng(seed)
        cand = np.where(vecs.sum(axis=1) >= 4)[0]
        add(name, int(rng.choice(cand)))
    return out[:8]


def job(args):
    vname, vec, hand_idx, seed, budget = args
    from experiments.circular_v2.r2511 import routes as R
    from experiments.circular_v2.r25102 import hand_search as HS
    from experiments.circular_v2.r25102 import engine_hand as EH
    pool, _d, fillers, df = _pool()
    deck = build_deck(pool, vec, fillers)
    main = [int(c) for c in deck["main"]]
    fill_all = [int(c) for c in deck.get("fillers") or []]
    rng = np.random.default_rng(seed)
    hand = [int(x) for x in rng.choice(main, size=5, replace=False)]
    opts = {"inert_cids": fill_all, "inert_mode": "strict",
            "forbid_deck_cids": fill_all, "forbid_extra_cids": fill_all}
    t0 = time.time()
    res = HS.solve_hand(pool, deck, hand, opts=opts, max_depth=10,
                        max_expansions=budget, time_limit=6.0,
                        max_states=700, route_cap=2, experiment="r2511:verify",
                        compute_capabilities="routes", return_states=True)
    routes = [r for r in (res.get("routes") or []) if r.get("steps")]
    eng = None
    if routes:
        r = max(routes, key=lambda x: len(x.get("steps") or []))
        try:
            v = EH.verify_route(deck, hand, r, seed=7)
            eng = {"ok": bool(v.get("ok")),
                   "executed": (v.get("chosen") or {}).get("executed"),
                   "zones_match": (v.get("chosen") or {}).get(
                       "zones_match_model"),
                   "seconds": (v.get("chosen") or {}).get("seconds")}
        except Exception as e:
            eng = {"ok": False, "error": str(e)[:200]}
    hvec = [sum(1 for c in hand if int(c) == int(comp))
            for comp in K.COMPONENTS]
    return {"deck": vname, "vec": list(vec), "hand_idx": int(hand_idx),
            "hand": hand, "hvec": hvec, "status": res.get("status"),
            "n_states": res.get("n_states"),
            "has_expand": bool(routes),
            "engine": eng,
            "seconds": round(time.time() - t0, 3)}


def seed_for(tag, name, j):
    return int.from_bytes(hashlib.sha256(
        ("%s|%s|%d" % (tag, name, j)).encode()).digest()[:4], "little")


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(c - h) / d, (c + h) / d]
