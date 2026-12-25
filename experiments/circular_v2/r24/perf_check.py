"""Correctness, determinism, order and engine timing checks for R24."""
import random
import time
from concurrent.futures import ProcessPoolExecutor

from . import counterfactual as CFT
from . import engine_drive as ED
from . import paths
from . import perf_util as PU
from . import probe_data as PD
from . import solver as SV


def algo(deck, hands):
    out = {}
    for name in ("dfs", "bfs"):
        rows = []
        for h in hands:
            res, _, dt = PU.solve_timed(deck, h, algo=name)
            rows.append({"ms": dt * 1000, "nodes": res["nodes"],
                         "sig": PU.sig_set(res), **PU.hand_features(res)})
        out[name] = {"mean_ms": round(sum(r["ms"] for r in rows)
                                      / len(rows), 1),
                     "mean_nodes": round(sum(r["nodes"] for r in rows)
                                         / len(rows), 1),
                     "effective": sum(1 for r in rows if r["effective"]),
                     "mean_cap": round(sum(r["cap_count"] for r in rows)
                                       / len(rows), 2),
                     "rows": rows}
    same = sum(1 for a, b in zip(out["dfs"]["rows"], out["bfs"]["rows"])
               if a["sig"] == b["sig"])
    for k in ("dfs", "bfs"):
        for r in out[k]["rows"]:
            r.pop("sig")
    out["same_sig_sets"] = same
    out["n_hands"] = len(hands)
    return out


def determinism(deck, hand):
    hashes = [PU.json_hash(CFT.analyze_hand(deck, hand)) for _ in range(3)]
    res1, _, _ = PU.solve_timed(deck, hand)
    res2, _, _ = PU.solve_timed(deck, hand)
    return {"analyze_hand_hashes_equal": len(set(hashes)) == 1,
            "solver_sig_equal": PU.sig_set(res1) == PU.sig_set(res2),
            "hash": hashes[0][:16]}


def order(deck, hand):
    base_res, _, _ = PU.solve_timed(deck, hand)
    base = (PU.sig_set(base_res), PU.hand_features(base_res))
    base_feat = PU.hand_features(base_res)
    rng = random.Random(5)
    shuffles, sig_eq, feat_eq = 0, 0, 0
    for _ in range(10):
        h2 = list(hand)
        rng.shuffle(h2)
        r2, _, _ = PU.solve_timed(deck, h2)
        shuffles += 1
        if PU.hand_features(r2) == base_feat:
            feat_eq += 1
        if (PU.sig_set(r2), PU.hand_features(r2)) == base:
            sig_eq += 1
    d_rev = {"main": list(reversed(deck["main"])),
             "extra": list(reversed(deck["extra"])), "name": deck["name"]}
    r3, _, _ = PU.solve_timed(d_rev, hand)
    e_rev = {"main": list(deck["main"]),
             "extra": list(reversed(deck["extra"])), "name": deck["name"]}
    r4, _, _ = PU.solve_timed(e_rev, hand)
    return {"hand_shuffles": shuffles, "hand_shuffle_sig_equal": sig_eq,
            "hand_shuffle_features_equal": feat_eq,
            "reversed_main_equal": (PU.sig_set(r3), PU.hand_features(r3))
            == base,
            "reversed_extra_equal": (PU.sig_set(r4), PU.hand_features(r4))
            == base,
            "note": "canon_sig embeds pending inst_uid, so shuffles can "
                    "change sig strings while semantic features stay equal"}


def workers(hands, deck_name="zhanji"):
    args = [(deck_name, h) for h in hands]
    seq = [PU._worker_hand(a) for a in args]
    try:
        with ProcessPoolExecutor(max_workers=2) as ex:
            par = list(ex.map(PU._worker_hand, args))
        mode = "process"
    except Exception as exc:
        par = seq
        mode = "failed: %r" % (exc,)
    return {"mode": mode, "n_hands": len(hands),
            "results_equal": par == seq,
            "features": [{"effective": r["effective"],
                          "cap_count": r["cap_count"], "nodes": r["nodes"]}
                         for r in seq]}


def engine(deck, hand):
    ev = paths.read_json(paths.OUT / "engine_validation_r24.json") or {}
    probe = next(p for p in PD.PROBES if p.get("card") == 92895501)
    t0 = time.perf_counter()
    run_ = ED.run_steps(probe, max_steps=30)
    one_s = round(time.perf_counter() - t0, 3)
    BC, Driver, CFn = ED._bc()
    spec = ED.build_spec({"setup": {"hand": hand, "deck": deck["main"],
                                    "extra": deck["extra"]},
                          "self_player": 0})
    t0 = time.perf_counter()
    drv = Driver(spec)
    p = drv.ev.get("prompt")
    CFn.prompt_choices(p) if p else None
    raw_s = round(time.perf_counter() - t0, 3)
    drv.close()
    arena = {"available": False}
    try:
        from experiments.circular_v2.r17.arena import (ArenaSession,
                                                        arena_available)
        arena["available"] = bool(arena_available())
        if arena["available"]:
            t0 = time.perf_counter()
            sess = ArenaSession(spec, mode="v2", extended=True)
            ev_ = sess.advance()
            arena["create_prompt_s"] = round(time.perf_counter() - t0, 3)
            arena["prompt"] = bool(ev_.get("prompt"))
            sess.close()
    except Exception as exc:
        arena["error"] = repr(exc)
    return {"engine_validation_all_probes_s": ev.get("elapsed_s"),
            "engine_validation_probes": (ev.get("stats") or {}).get("probes"),
            "single_probe_s": one_s,
            "probe_steps": len(run_.get("steps") or ()),
            "raw_ocgcore_create_prompt_s": raw_s,
            "r17_arena": arena}
