"""Experiment C helpers: provenance, coverage, classification, pool runs."""
import time
from collections import Counter

from experiments.circular_v2.r254 import profile as PR
from experiments.circular_v2.r255 import counterfactual as CF
from experiments.circular_v2.r255 import negative_controls as NC
from experiments.circular_v2.r255 import output as OUT, paths as P, planner as PL
from experiments.circular_v2.r255 import pool_validate as PV
from experiments.circular_v2.r255 import semantics as SM, support_index as SI
from experiments.circular_v2.r255 import synthesize as SY


def _rss_kb():
    try:
        import psutil
        return int(psutil.Process().memory_info().rss // 1024)
    except Exception:
        return None


def cache_stats():
    return {
        "semantics_card_actions": SM.card_actions.cache_info()._asdict(),
        "support_scan": SI._scan.cache_info()._asdict(),
    }


def cover_pool(n=50):
    mp = SI.load_mechanism_pool()
    pools = P.read_json(P.R254_OUT / "cross_archetype_pools.json")["pools"]
    pool50 = [int(c["cid"]) for c in pools["50"]["cards"]]
    cids = []
    src = {}
    for c in mp["cids"]:
        c = int(c)
        if c not in cids:
            cids.append(c)
            src[str(c)] = mp["sources"].get(str(c), "mechanism")
        if len(cids) >= n:
            break
    for c in pool50:
        if c not in cids and len(cids) < n:
            cids.append(c)
            src[str(c)] = "frozen_pool50"
    rec = {"schema": "r255_mechanism_cover_pool_v1",
           "size": len(cids), "cids": cids, "sources": src,
           "sha256_cids": P.canonical_sha(cids),
           "selection": "generic_text_pattern_mechanism_then_frozen_pool50",
           "note": "no card relations or combo answers used"}
    return rec


def provenance():
    pools = P.read_json(P.R254_OUT / "cross_archetype_pools.json")["pools"]
    out = {}
    for k, p in pools.items():
        out[k] = {"sha256_cids": p.get("sha256_cids"),
                  "seed": p.get("seed"),
                  "source_counts": p.get("source_counts"),
                  "selection": p.get("selection")}
    decks = [p.name for p in sorted(P.R23_DECKS.glob("*.ydk"))] \
        if P.R23_DECKS.exists() else []
    mp = SI.load_mechanism_pool()
    return {
        "schema": "r255_pool_provenance_v1",
        "frozen_r254_pools": out,
        "mechanism_pool": {"sha256_cids": mp.get("sha256_cids"),
                           "size": len(mp.get("cids") or ()),
                           "selection": mp.get("selection"),
                           "sources": dict(Counter(
                               mp.get("sources", {}).values()))},
        "real_host_decks_available": decks,
        "manual_test_samples_used_in_unguided_search": [],
        "cover_pool": cover_pool(),
    }


def mode_a_replay():
    """Known positive replay through the generic compiler and engine."""
    found = []
    specs = [
        ("foolish_shaddoll", [81439173], [81439173, 30328508, 4939890],
         {"max_depth": 3, "max_states": 140, "max_plans": 6, "target_cap": 3}),
        ("one_for_one_shadow_mist", [2295440], [2295440, 50720316],
         {"max_depth": 3, "max_states": 120, "max_plans": 4, "target_cap": 3}),
    ]
    for name, start, uni, opts in specs:
        r = PL.plan_from_start(start, uni, opts)
        ok = []
        for p in r.get("plans") or ():
            if len(p.get("steps") or ()) < 2:
                continue
            v = SY.verify_plan(p)
            if v["ok"]:
                cf = CF.counterfactual_suite(v)
                ok.append({"plan": p, "tactic": v["tactic"],
                           "level": "T6" if cf.get("confirmed") else v["level"],
                           "counterfactual": cf})
        found.append({"name": name, "verified": len(ok),
                      "tactics": ok[:3]})
    return {"schema": "r255_mode_a_known_replay_v1",
            "note": "known positive replay only; not counted in B/C/D",
            "results": found}


def _cross_series(cards):
    sets = []
    for c in cards:
        try:
            sc = set(int(x) for x in (PR.profile(int(c)).get("setcodes")
                                      or ()) if int(x) != 0)
        except Exception:
            sc = set()
        sets.append(sc)
    if not sets or any(not s for s in sets):
        return True
    inter = set.intersection(*sets)
    return not bool(inter)


def _resource_cross_use(plan):
    if plan.get("deps"):
        return True
    cards = set(int(c) for c in plan.get("cards") or ())
    if len(cards) < 2:
        return False
    for s in plan.get("steps") or ():
        me = int(s.get("card") or 0)
        for k in ("search", "targets", "discard"):
            if any(x and int(x) != me for x in s.get(k) or ()):
                return True
        if any(int(c.get("cid") or 0) != me for c in s.get("costs") or ()):
            return True
    for o in plan.get("outcomes") or ():
        me = int(o.get("card") or 0)
        for m in o.get("moves") or ():
            t = m.get("target")
            if t and int(t) != me:
                return True
    return bool(plan.get("support"))


def classify_tactics(pool_stats):
    rows = []
    for v in pool_stats.get("verified_tactics") or ():
        p = v.get("plan") or ()
        cards = [int(c) for c in p.get("cards") or ()]
        steps = p.get("steps") or ()
        deps = p.get("deps") or []
        tac = v.get("tactic") or {}
        eng = tac.get("engine") or {}
        checks_ok = bool(eng.get("checks")) and all(eng["checks"].values())
        verified = bool(eng.get("ok") and eng.get("executed") and checks_ok)
        rows.append({
            "pool": pool_stats.get("pool_size"), "cards": cards,
            "names": [P.name(c) for c in cards],
            "n_cards": len(cards), "n_steps": len(steps),
            "n_deps": len(deps), "level": tac.get("level"),
            "multi_step": len(steps) >= 2,
            "family": ("one_for_one_cost_to_deck_target"
                       if 2295440 in cards else
                       ("tear_scheiren_hand_discard_body"
                        if 572850 in cards and len(cards) == 2 else
                        "specific_other")),
            "status": tac.get("status"),
            "cross_series": _cross_series(cards),
            "resource_cross_use": _resource_cross_use(p),
            "complete_tactic": verified,
            "payoffs": p.get("payoffs"),
            "plan": p, "source": v.get("source"),
            "relation": v.get("relation"),
            "counterfactual_confirmed": bool(v.get("counterfactual") and
                                             v["counterfactual"].get("confirmed")),
            "counterfactual": v.get("counterfactual"),
            "substitutable_components": (v.get("counterfactual") or {}).get("substitute_works") or [],
            "checks": v.get("engine_checks"),
            "tactic": tac,
            "not_in_r254_verified": True,
            "external": p.get("external"),
        })
    return rows


def run_pools(opts=None):
    o = dict({"50": {"plan_strata_n": None, "plan_time_budget": 420.0,
                     "engine_attempt_limit": 80,
                     "counterfactual_limit": 25},
              "100": {"plan_strata_n": 10, "plan_time_budget": 200.0,
                      "engine_attempt_limit": 50,
                      "counterfactual_limit": 15},
              "200": {"plan_strata_n": 10, "plan_time_budget": 220.0,
                      "engine_attempt_limit": 50,
                      "counterfactual_limit": 15}}, **(opts or {}))
    out = {}
    for k in ("50", "100", "200"):
        st = PV.validate_pool(k, o[k], regenerate_candidates=True)
        out[k] = st
        P.write_json(P.OUT / ("pool_validation_%s.json" % k), st)
    return out
