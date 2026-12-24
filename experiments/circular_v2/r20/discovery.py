"""Active tactic discovery: category-balanced fresh-hand search and extraction."""
import multiprocessing as mp
import time
from collections import Counter

from ..r19 import coverage as CV
from ..r19 import coverage_match as CM
from ..r19 import paths as P19
from . import audit_common as AC
from . import paths
from .discovery_features import (STRATEGIES, hand_features,
                                 select_for_strategy, tactic_refs)
from .discovery_worker import (_derive_hm, _match_new, _t1_transfer,
                               discover_task)

DISCOVERY_SEED_START = 7101
POOL_SIZE = 300


def run_discovery(n_per_strategy=20, pool_size=POOL_SIZE, workers=14,
                  budget=400, time_limit=5.0, force=False,
                  seed_start=DISCOVERY_SEED_START):
    t0 = time.perf_counter()
    AC.init_worker()
    fixed = AC.state()["tactics"]
    refs = tactic_refs(fixed)
    deck = P19.OUT / "decks" / "yaosheng_r19_free.ydk"
    opp = paths.ROOT / paths.DECKS["user_zhanji"]
    deck_c, extra_c = AC.deck_counts(deck)
    pool = []
    for seed in range(seed_start, seed_start + pool_size):
        _spec, meta = AC.build_spec(deck, opp, seed)
        hand = [int(c) for c in meta["expected_self_opening"]] + \
            [int(meta["expected_next_draw_self"])]
        pool.append({"seed": seed, "hand": hand,
                     "features": hand_features(hand, deck_c, extra_c,
                                               fixed, refs)})
    strategies, selected = [], []
    for strat in STRATEGIES:
        sel = select_for_strategy(pool, strat, n_per_strategy)
        strategies.append(sel)
        for item in sel["selected"]:
            selected.append({"seed": item["seed"],
                             "category": item["category"],
                             "strategy": strat})
    by_seed = {}
    for item in selected:
        by_seed.setdefault(item["seed"], item)
    cache_dir = paths.ensure(paths.CACHE / "discovery")
    tasks = []
    for seed, item in sorted(by_seed.items()):
        tasks.append({
            "seed": seed, "category": item["category"],
            "strategy": item["strategy"], "self_deck": str(deck),
            "opp_deck": str(opp), "group": "B_yaosheng_vs_zhanji",
            "budget": budget, "time_limit": time_limit, "force": force,
            "cache_path": str(cache_dir / f"search_{seed}.json")})
    if workers <= 1:
        results = [discover_task(t) for t in tasks]
    else:
        ctx = mp.get_context("spawn")
        with ctx.Pool(processes=workers) as pool_mp:
            results = list(pool_mp.imap_unordered(discover_task, tasks,
                                                  chunksize=1))
    res_by_seed = {r["seed"]: r for r in results}
    for s in strategies:
        seeds = [x["seed"] for x in s["selected"]]
        s["outcomes"] = {
            "n": len(seeds),
            "wins": sum(1 for x in seeds if res_by_seed[x].get("win")),
            "new_tactics": sum(
                1 for x in seeds
                if res_by_seed[x].get("new_tactic") is not None),
            "categories": dict(Counter(x["category"] for x in s["selected"])),
        }
    new_tactics, seen_digest = [], set()
    for r in sorted(results, key=lambda x: x["seed"]):
        if not r.get("win") or not r.get("new_tactic"):
            continue
        t = r["new_tactic"]
        dg = t["source_route_digest"]
        if dg in seen_digest:
            continue
        seen_digest.add(dg)
        hand = [int(c) for c in t["opening_hand"]]
        deck_c2, extra_c2 = AC.deck_counts(t["self_deck"])
        t["hand_already_matched_by_db"] = any(
            CM.hand_clause_ok(dict(cl), Counter(hand), deck_c2, extra_c2)
            for x in fixed for cl in (x.get("clauses") or [x]))
        new_tactics.append(t)

    def covered(tactics, hands):
        out = []
        for h in hands:
            hc = Counter(int(c) for c in h)
            if any(CM.hand_clause_ok(dict(cl), hc, deck_c, extra_c)
                   for t in tactics for cl in (t.get("clauses") or [t])):
                out.append(tuple(sorted(h)))
        return out
    pool_hands = [p["hand"] for p in pool]
    cov_fixed = set(covered(fixed, pool_hands))
    cov_new = set(covered(fixed + new_tactics, pool_hands))
    static_fixed = CV.CoverageEngine(fixed).evaluate(
        deck_c, extra_counts=extra_c)["percent"]
    static_new = CV.CoverageEngine(fixed + new_tactics).evaluate(
        deck_c, extra_counts=extra_c)["percent"]
    acc = P19.read_json(P19.OUT / "acceptance.json")["records"]
    disc_acc = [r["opening_hand"] for r in acc
                if r["profile"] == "yaosheng" and r["variant"] == "free"]
    for t in new_tactics:
        d2, e2 = AC.deck_counts(t["self_deck"])
        cand = [p for p in pool if _match_new(t, p["hand"], d2, e2) and
                tuple(sorted(p["hand"])) not in cov_fixed][:3]
        t["transfer_tests"] = [
            _t1_transfer({"self_deck": str(deck), "opp_deck": str(opp),
                          "seed": p["seed"], "plan": t["plan"]})
            for p in cand]
        t["new_hands_on_pool"] = len([
            p for p in pool if _match_new(t, p["hand"], d2, e2) and
            tuple(sorted(p["hand"])) not in cov_fixed])
    out = {
        "deck": paths.rel(deck), "opp_deck": paths.rel(opp),
        "seed_start": seed_start, "pool_size": pool_size,
        "n_per_strategy": n_per_strategy, "budget": budget,
        "time_limit": time_limit,
        "category_counts_pool": dict(Counter(
            p["features"]["category"] for p in pool)),
        "strategies": strategies,
        "selected_unique_seeds": len(tasks), "search_results": {
            "n": len(results),
            "wins": sum(1 for r in results if r.get("win")),
            "proven_no_lethal": sum(
                1 for r in results if r.get("status") == "PROVEN_NO_LETHAL"),
            "elapsed": sum((r.get("elapsed_sec") or 0) for r in results)},
        "new_tactics_count": len(new_tactics),
        "new_tactics": new_tactics,
        "coverage": {
            "fixed_static_percent_pool": static_fixed,
            "with_new_static_percent_pool": static_new,
            "pool_hands_matched_fixed": len(cov_fixed),
            "pool_hands_matched_with_new": len(cov_new),
            "independent_new_pool_hands": len(cov_new - cov_fixed),
            "acceptance_yaosheng_free_matched_fixed": len(
                covered(fixed, disc_acc)),
            "acceptance_yaosheng_free_matched_with_new": len(
                covered(fixed + new_tactics, disc_acc)),
        },
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    kept, seen_sig = [], set()
    for t in sorted(new_tactics, key=lambda x: (
            -int(x.get("new_hands_on_pool", 0)), x["tactic_id"])):
        if not (int(t.get("new_hands_on_pool", 0)) > 0 or
                not t.get("hand_already_matched_by_db")):
            continue
        if t["constraint_signature"] in seen_sig:
            continue
        seen_sig.add(t["constraint_signature"])
        kept.append(t)
    out["compression"] = {
        "extracted": len(new_tactics), "kept": len(kept),
        "dropped_zero_contribution_or_duplicate": len(new_tactics) - len(kept),
        "rule": ("drop tactics whose hand_min already matched by DB and "
                 "with zero new pool hands; drop duplicate signatures")}
    paths.write_json(paths.OUT / "discovery.json", out)
    db = paths.read_json(paths.OUT / "tactics_db_fixed.json")
    append = []
    for t in kept:
        t2 = dict(t)
        t2["clauses"] = [{"hand_min": t["hand_min"]}]
        append.append(t2)
    db2 = dict(db)
    db2["tactics"] = list(db.get("tactics") or []) + append
    db2["db_version"] = "r20_fixed_v2_with_discovery"
    db2["added_tactics"] = [t["tactic_id"] for t in kept]
    paths.write_json(paths.OUT / "tactics_db_fixed_v2.json", db2)
    return {k: v for k, v in out.items() if k != "new_tactics" and
            k != "strategies"}
