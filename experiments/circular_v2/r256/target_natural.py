"""Replay target-group verified tactics on natural sampled opening hands."""
import time
from collections import Counter

from . import paths as P, replay as RP
from .validate_helpers import sample_hands


def run(run_name="exp_A_target_laplace", target=88021907,
        n_hands=200, seed=4200, max_replay=80):
    rr = P.read_json(P.OUT / "runs" / ("%s.json" % run_name))
    main = [int(c) for c, n in sorted(rr["main_counts"].items())
            for _ in range(int(n))]
    extra = [int(c) for c, n in sorted(rr["extra_counts"].items())
             for _ in range(int(n))]
    deck = RP.deck_dict(main, extra)
    mc, ec = Counter(main), Counter(extra)
    db = P.read_json(P.OUT / "tactics" / "small.json")
    tids = {t["id"] for t in db["tactics"]
            if int((t.get("goal") or {}).get("target") or 0) == int(target)}
    ts = [t for t in db["tactics"] if t["id"] in tids]
    hands = sample_hands(main, n_hands, seed)
    t0 = time.time()
    n_feas = n_ok = n_fail = n_played = 0
    outcomes, first_ok, first_fail = [], None, None
    for i, hand in enumerate(hands):
        hit = None
        for t in ts:
            asg = RP.feasible_for_hand(t, mc, ec, hand)
            if asg is not None:
                hit = (t, asg)
                break
        if hit is None:
            continue
        n_feas += 1
        if n_played >= max_replay:
            continue
        n_played += 1
        t, asg = hit
        ev = RP.replay_tactic(t, deck, hand, asg)
        rec = {"i": i, "hand": hand, "tactic_id": t["id"],
               "source": t["source"], "ok": bool(ev.get("ok")),
               "steps": ev.get("steps"), "final_zones": ev.get("final_zones"),
               "g3_granted_negate": ev.get("g3_granted_negate"),
               "error": ev.get("error"), "mismatch": ev.get("mismatch")}
        outcomes.append(rec)
        if ev.get("ok"):
            n_ok += 1
            if first_ok is None:
                first_ok = rec
        else:
            n_fail += 1
            if first_fail is None:
                first_fail = rec
    out = {
        "schema": "r256_target_natural_v1", "run": run_name,
        "target": int(target), "n_target_tactics": len(ts),
        "n_hands": len(hands), "seed": int(seed),
        "n_target_feasible": n_feas,
        "n_replayed": n_played, "n_engine_ok": n_ok,
        "n_engine_fail": n_fail,
        "target_feasible_rate": n_feas / max(1, len(hands)),
        "engine_ok_given_feasible": n_ok / max(1, n_played),
        "first_ok": first_ok, "first_fail": first_fail,
        "outcomes": outcomes,
        "wall_s": round(time.time() - t0, 2),
    }
    P.write_json(P.OUT / "validation" / ("%s_target_natural.json" % run_name),
                 out)
    return out


if __name__ == "__main__":
    r = run()
    print({k: r[k] for k in ("n_hands", "n_target_feasible", "n_replayed",
                             "n_engine_ok", "n_engine_fail",
                             "target_feasible_rate", "wall_s")})
