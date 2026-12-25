"""Cross-archetype candidate discovery over frozen card pools."""
import time
from collections import Counter

from experiments.circular_v2.r251 import cards as AC
from . import paths as P, profile as PR, relations as REL, tactics as TA
from .pool_candidates import (_series, _same_series, _rel_candidates,
    _chain_candidates, _hyper_candidates, _path_b, _dedupe)

"""Cross-archetype candidate discovery over frozen card pools."""
import time
from collections import Counter, defaultdict

from experiments.circular_v2.r251 import cards as AC
from . import axes as AX, paths as P, pool_builder as PB, profile as PR
from . import profile_rules as R, relations as REL, tactics as TA

GENERIC_TAGS = ("search", "special_summon", "negate", "removal",
                "field_body", "draw")


def _rss_kb():
    try:
        import psutil
        return int(psutil.Process().memory_info().rss // 1024)
    except Exception:
        return None


def pool_deck(cids):
    main, extra = [], []
    for c in cids:
        (extra if AC.is_extra(int(c)) else main).append(int(c))
    return {"main": main, "extra": extra, "side": []}


CHAIN_TYPES = ("search", "special_summon_deck", "special_summon_extra",
               "special_summon_grave", "special_summon_hand", "revive",
               "send_to_grave", "to_hand", "recover", "recycle",
               "place_field", "set")


def _verify_extra_candidate(cand, limit_targets=1):
    deck = pool_deck(cand["cards"])
    fill = [89631139] * max(0, 40 - len(deck["main"]))
    deck["main"] = deck["main"] + fill
    t = int(cand["target"])
    deck["extra"] = [t]
    res = TA.solve_target(deck, t, max_hand=min(3, len(cand["materials"])),
                          budget=20000, max_solutions=2, verify=True)
    return {"target": t, "solver_ok": res["solver_ok"],
            "n_compiled": res["n_compiled"],
            "statuses": [x["status"] for x in res["tactics"]],
            "tactics": [{"hand_req": x["hand_req"], "status": x["status"],
                         "engine": x.get("engine")}
                        for x in res["tactics"][:2]]}


def discover_pool(pool_rec, verify_limit=2):
    t0 = time.time()
    cids = [int(c) for c in pool_rec["cids"]]
    deck = pool_deck(cids)
    t1 = time.time()
    graph = REL.build_graph(deck)
    t2 = time.time()
    profiles = {c: PR.profile(c) for c in cids}
    t3 = time.time()
    series = _series(profiles)
    cands = []
    cands += _rel_candidates(graph, profiles, series)
    cands += _chain_candidates(graph, profiles, series)
    cands += _hyper_candidates(graph, profiles, series)
    cands = _dedupe(cands)
    path_b = _path_b(profiles, series, cids)
    for c in cands:
        if c.get("generic_staple") or (
                not series.get(c.get("cards", [0])[0])
                if len(c.get("cards") or ()) == 2 else
                "generic_member" in c.get("flags", ())):
            c["classification"] = "generic_staple_not_new_axis"
        elif "identity_or_cost_dependency" in c.get("flags", ()):
            c["classification"] = "identity_or_cost_dependency_not_combo"
        else:
            c["classification"] = "specific_cross_series_candidate"
    cands.sort(key=lambda c: (
        c.get("classification") != "specific_cross_series_candidate",
        c.get("path") != "A_hyperedge_materials",
        bool(c.get("flags")), len(c.get("cards") or []),
        tuple(c.get("cards") or [])))
    verified = []
    for cand in cands:
        if len(verified) >= verify_limit:
            break
        if cand.get("path") == "A_hyperedge_materials" and \
                not cand.get("generic_staple"):
            try:
                r = _verify_extra_candidate(cand)
                cand["engine_verification"] = r
                if r.get("statuses"):
                    verified.append(cand["cards"])
            except Exception as exc:
                cand["engine_verification"] = {
                    "error": type(exc).__name__ + ":" + str(exc)}
    classes = Counter()
    for c in cands:
        if c.get("generic_staple"):
            classes["generic_staple"] += 1
        elif "identity_or_cost_dependency" in c.get("flags", ()):
            classes["identity_or_cost_dependency"] += 1
        elif "generic_member" in c.get("flags", ()):
            classes["contains_generic_member"] += 1
        elif "filter_not_narrow" in c.get("flags", ()):
            classes["filter_not_narrow"] += 1
        else:
            classes["specific_resource_candidate"] += 1
    return {
        "schema": "r254_cross_archetype_v1",
        "pool_size": len(cids), "pool_sha256": pool_rec["sha256_cids"],
        "seed": pool_rec.get("seed"),
        "timing_sec": {"graph": round(t2 - t1, 2),
                       "profiles": round(t3 - t2, 2),
                       "total": round(time.time() - t0, 2)},
        "graph_stats": graph["stats"],
        "n_candidates": len(cands),
        "candidate_classes": dict(classes),
        "classification_counts": dict(Counter(
            c.get("classification", "").split(":")[0] for c in cands)),
        "candidates": cands,
        "candidates_total": len(cands),
        "candidates_truncated": 0,
        "path_b_capabilities": path_b,
        "engine_verified_candidates": verified,
        "maxrss_kb": _rss_kb(),
        "failure_note": ("no engine-verified cross-archetype candidate"
                         if not verified else None),
    }
