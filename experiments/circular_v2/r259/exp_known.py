"""Experiment A: cold re-discovery of known combos from pool cards only."""
import hashlib
import time

from . import build_core as BC, mixed_pools as MP, paths as P, poolindex as PI
from . import tactic_discover as TD, universe as UN, witch_probe as WP
from .discover_target import discover_target  # noqa


def _h(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def _distractors(exclude, k=6, seed=259):
    doc = MP.load_pool("mixed_100")
    pool = [c for c in doc["main_cids"] + doc["extra_cids"]
            if c not in set(exclude)]
    pool.sort(key=lambda c: _h(seed, "distr", c))
    main_d, extra_d = [], []
    for c in pool:
        if len(main_d) + len(extra_d) >= k:
            break
        from experiments.circular_v2.r251 import cards as C
        (extra_d if C.is_extra(c) else main_d).append(c)
    return main_d, extra_d


def make_case_pool(name, main_cids, extra_cids, distractors=6, seed=259):
    from experiments.circular_v2.r251 import cards as C
    main_cids = [int(c) for c in main_cids if not C.is_extra(int(c))]
    extra_cids = [int(c) for c in extra_cids if C.is_extra(int(c))]
    dm, dx = _distractors(main_cids + extra_cids, k=distractors, seed=seed)
    main_c = sorted(set(main_cids + dm), key=lambda c: _h(seed, name, c))
    extra_c = sorted(set(extra_cids + dx), key=lambda c: _h(seed, name, "x", c))
    doc = {"schema": "r259_pool_v1", "name": "case_%s" % name,
           "seed": int(seed), "size": len(main_c) + len(extra_c),
           "main_cids": main_c, "extra_cids": extra_c,
           "main_count": len(main_c), "extra_count": len(extra_c),
           "sha256": hashlib.sha256(
               (",".join(map(str, main_c)) + ",".join(map(str, extra_c))).encode()
           ).hexdigest()}
    P.ensure(P.POOLS)
    P.write_json(P.POOLS / ("case_%s.json" % name), doc)
    return doc


def _pool_cards(deck_name):
    from experiments.circular_v2.r258 import paths as P258
    yd = P258.read_ydk(P258.R23_DECKS / (deck_name + ".ydk"))
    return yd["main"], yd["extra"]


def _refs(t, cids):
    plan = t.get("plan") or {}
    used = set()
    for s in plan.get("steps") or ():
        if s.get("card"):
            used.add(int(s["card"]))
        for key in ("targets", "search", "materials"):
            for x in s.get(key) or ():
                if x:
                    used.add(int(x))
        for c in s.get("costs") or ():
            if c.get("cid") is not None:
                used.add(int(c["cid"]))
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            if mv.get("target") and str(mv.get("op")) not in (
                    "discard", "discard_effect", "send_to_grave", "to_deck"):
                used.add(int(mv["target"]))
    return sorted(set(int(c) for c in cids) & used)


CASES = [
    {"name": "foolish_gy", "target": 81439173,
     "main": [81439173, 30328508, 4939890], "extra": [],
     "expect": [30328508, 4939890], "distractors": 6},
    {"name": "rescue_ace", "target": 37617348,
     "main": [37617348, 37495766, 38339996, 64612053], "extra": [],
     "expect": [37495766, 38339996, 64612053], "distractors": 6},
    {"name": "icebarrier", "target": 70703416,
     "deck": "icebarrier_40", "main": [], "extra": [],
     "expect": [9396662, 52687917, 70980824], "distractors": 0},
    {"name": "zhanji", "target": 36521307,
     "deck": "zhanji", "main": [], "extra": [],
     "expect": [16360142, 17946349, 27182739, 85692042, 9608555,
                88021907, 15248594, 12450071], "distractors": 0},
    {"name": "yaosheng_jushen", "target": 12375297,
     "deck": "yaosheng", "main": [81439173], "extra": [],
     "expect": [13597785, 56651978, 59581480, 85976588, 10266279,
                70488851, 5914858, 25661743], "distractors": 0},
    {"name": "vs_attribute", "target": 14558127,
     "deck": "vs", "main": [14558127, 23434538], "extra": [],
     "expect": [9091064, 29302858, 60883493, 77894049, 55688914,
                93156774, 92895501, 29280200, 91073013], "distractors": 0,
     "note": "VS quick effects reveal an attribute via select_matching HAND "
             "cost with empty filter; attribute constraint is unmodeled in "
             "r255 semantics, so generic discovery cannot represent it."},
    {"name": "witch_strike", "target": 36458063,
     "main": [36458063, 78700060, 7672244, 423585, 3019642, 3376703,
              41420027, 43340443, 40605147, 32807846, 36521307, 16360142],
     "extra": [], "expect": [78700060, 7672244, 423585, 41420027],
     "distractors": 6},
]


def run_case(case, seed=259, max_starts=12, max_plans=8, max_verify=16,
             time_limit=60.0, extra_max_verify=6):
    t0 = time.perf_counter()
    if case.get("deck"):
        dm, dx = _pool_cards(case["deck"])
        main = list(dm) + list(case.get("main") or [])
        extra = list(dx) + list(case.get("extra") or [])
    else:
        main, extra = list(case["main"]), list(case.get("extra") or [])
    make_case_pool(case["name"], main, extra,
                   distractors=int(case.get("distractors", 0)), seed=seed)
    pdoc = MP.load_pool("case_%s" % case["name"])
    idx = PI.PoolIndex("case_%s" % case["name"], pdoc["main_cids"],
                       pdoc["extra_cids"])
    target = int(case["target"])
    res = discover_target(idx, target, max_starts=max_starts,
                             max_verify=max_verify,
                             time_limit=time_limit, seed=seed)
    verified = res.get("verified") or []
    matches = []
    for t in verified:
        r = _refs(t, case["expect"])
        if r:
            matches.append({"id": t.get("id"), "evidence": t.get("evidence"),
                            "starter": t.get("starter"),
                            "matched_expected": r,
                            "steps": [(s.get("op"), s.get("card"),
                                       s.get("effect"))
                                      for s in (t.get("plan") or {})
                                      .get("steps") or ()],
                            "hand": (t.get("plan") or {}).get("hand_init"),
                            "external": (t.get("plan") or {}).get("external")})
    out = {
        "case": case["name"], "target": target, "note": case.get("note"),
        "target_name": P.card_name(target),
        "pool_size": idx.summary(),
        "stats": res.get("stats"),
        "n_verified": len(verified),
        "n_expected_matches": len(matches),
        "rediscovered": bool(matches),
        "matches": matches[:10],
        "verified_summary": [{
            "id": t.get("id"), "evidence": t.get("evidence"),
            "starter": t.get("starter"),
            "hand": (t.get("plan") or {}).get("hand_init"),
            "steps": [(s.get("op"), s.get("card"), s.get("effect"))
                      for s in (t.get("plan") or {}).get("steps") or ()],
            "external": (t.get("plan") or {}).get("external") or [],
        } for t in verified[:12]],
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "answer_label_used": False,
    }
    return out


def run_all(seed=259, cases=None):
    out = []
    for case in (cases or CASES):
        r = run_case(case, seed=seed)
        out.append(r)
        print("A %-18s target=%s verified=%s matches=%s %.1fs" % (
            r["case"], r["target"], r["n_verified"],
            r["n_expected_matches"], r["elapsed_s"]), flush=True)
    witch = WP.run_all()
    P.ensure(P.OUT / "experiments")
    doc = {"experiment": "A_known_cold_rediscovery", "seed": seed,
           "cases": out,
           "witch_preloaded_probes": {
               k: {"engine_verification": v.get("engine_verification"),
                   "checks": v.get("checks"), "ok": v.get("ok"),
                   "unused_script": v.get("unused_script"),
                   "classification": v.get("classification"),
                   "note": "preloaded Witch + opponent negator; reported separately"}
               for k, v in witch.items()},
           "summary": {
               "n_cases": len(out),
               "n_rediscovered": sum(1 for r in out if r["rediscovered"]),
               "n_verified_total": sum(r["n_verified"] for r in out),
               "witch_probes_ok": sum(
                   1 for v in witch.values() if v.get("engine_verification")),
           }}
    P.write_json(P.OUT / "experiments" / "exp_a_known.json", doc)
    return doc
