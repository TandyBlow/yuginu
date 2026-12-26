"""Experiment E: frozen held-out pool discovery and novelty classification."""
import glob
import hashlib
import time

from . import build_core as BC, composition as CO, mixed_pools as MP, paths as P
from . import poolindex as PI

KNOWN_CARD_LISTS = [
    {81439173, 30328508, 4939890, 37617348, 37495766, 38339996, 64612053,
     70703416, 9396662, 36521307, 16360142, 17946349, 27182739,
     15248594, 85692042, 9608555, 88021907, 12450071, 12375297, 10266279,
     13597785, 56651978, 59581480, 85976588, 36458063, 78700060,
     7672244, 423585, 14558127, 23434538, 42141493, 97268402, 94145021,
     10045474, 27204311},
]
KNOWN_MECHANISM_STARTERS = {81439173, 38339996, 70703416, 36521307,
                            37617348}


def history_inventory():
    """Card IDs appearing in pre-R25.9 project decks/pools (no R25.9 results)."""
    inv = set()
    for p in glob.glob(str(P.R23_DECKS / "*.ydk")) + \
            glob.glob(str(P.R25_DECKS / "*.ydk")):
        yd = P.read_ydk(p)
        inv |= set(yd["main"]) | set(yd["extra"])
    for name in ("mixed_50", "mixed_100", "mixed_200", "mixed_500",
                 "mixed_1000", "heldout"):
        try:
            d = MP.load_pool(name)
            inv |= set(d["main_cids"]) | set(d["extra_cids"])
        except Exception:
            pass
    r254 = P.read_json(P.R25_DECKS.parent.parent / "r254_results" /
                       "cross_archetype_pools.json")
    for v in r254["pools"].values():
        inv |= set(v["cids"])
    for p in glob.glob(str(P.R256_OUT / "pools" / "*.json")):
        d = P.read_json(p)
        inv |= set(d.get("main_cids") or []) | set(d.get("extra_cids") or [])
    return inv


def classify_tactic(t, inv, known_cards, rel_kinds=None):
    plan = t.get("plan") or {}
    cards = set(int(c) for c in (plan.get("hand_init") or ()) if c)
    for s in plan.get("steps") or ():
        for k in ("card", "target"):
            if s.get(k):
                cards.add(int(s[k]))
        for k in ("targets", "search", "materials"):
            for x in s.get(k) or ():
                if x:
                    cards.add(int(x))
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            if mv.get("target"):
                cards.add(int(mv["target"]))
    starter = t.get("starter")
    if starter:
        cards.add(int(starter))
    new_to_project = sorted(cards - inv)
    known_starter = starter in KNOWN_MECHANISM_STARTERS or \
        bool(cards & known_cards)
    extra_t = bool(t.get("extra_target")) or any(
        s.get("op") in ("xyz_summon", "link_summon", "synchro_summon",
                        "fusion_summon", "contact_fusion")
        for s in plan.get("steps") or ())
    kinds = rel_kinds or []
    if known_starter and not new_to_project and known_cards & cards:
        label = "known_route_rediscovered"
    elif new_to_project:
        label = "never_in_project_history"
    elif known_starter or extra_t:
        label = "known_mechanism_new_instance"
    else:
        # no joint engine-verified pair here; do not claim a new mechanism
        label = "unclassified_unknown"
    return {"label": label, "cards": sorted(cards),
            "new_to_project_history": new_to_project,
            "known_starter": bool(known_starter),
            "community_unknown": "unverified",
            "note": "community novelty cannot be verified offline; only "
                    "project-internal novelty is classified"}


def run_all(seed=259, max_starts=16, max_plans=6, max_verify=12,
            time_limit=60.0, extra_max_verify=4):
    t0 = time.perf_counter()
    P.ensure(P.OUT / "experiments")
    P.ensure(P.FREEZE)
    doc = MP.load_pool("heldout")
    pool_path = P.POOLS / "heldout.json"
    pool_sha = hashlib.sha256(pool_path.read_bytes()).hexdigest()
    freeze = {"pool": "heldout", "pool_file_sha256": pool_sha,
              "pool_sha256_field": doc.get("sha256"), "seed": seed,
              "budget": {"max_starts": max_starts, "max_plans": max_plans,
                         "max_verify": max_verify, "time_limit": time_limit,
                         "extra_max_verify": extra_max_verify},
              "frozen_before_discovery": True}
    P.write_json(P.FREEZE / "exp_e_heldout_freeze.json", freeze)
    idx = PI.PoolIndex("heldout", doc["main_cids"], doc["extra_cids"])
    disc = BC.discover_pool(idx, target=None, seed=seed,
                            max_starts=max_starts, max_plans=max_plans,
                            max_verify=max_verify, max_universe=48,
                            time_limit=time_limit,
                            extra_max_verify=extra_max_verify)
    tactics = disc["tactics"]
    inv = history_inventory()
    known = set().union(*KNOWN_CARD_LISTS)
    comp = CO.find_compositions(tactics, index=idx, max_pairs=200)
    kinds_by_pair = {(p["a"], p["b"]): p["kinds"] for p in comp["pairs"]}
    rows = []
    counts = {}
    for t in tactics:
        rel = []
        for (a, b), ks in kinds_by_pair.items():
            if t["id"] in (a, b):
                rel.extend(ks)
        cl = classify_tactic(t, inv, known, rel_kinds=rel)
        counts[cl["label"]] = counts.get(cl["label"], 0) + 1
        rows.append({
            "id": t.get("id"), "evidence": t.get("evidence"),
            "starter": t.get("starter"),
            "starter_name": P.card_name(t.get("starter")) if t.get("starter") else None,
            "steps": [(s.get("op"), s.get("card"), s.get("effect"))
                      for s in (t.get("plan") or {}).get("steps") or ()],
            "required_main": t.get("required_main"),
            "required_extra": t.get("required_extra"),
            "external": (t.get("plan") or {}).get("external") or [],
            "relations": sorted(set(rel)),
            "novelty": cl})
    out = {
        "experiment": "E_unknown_heldout", "seed": seed,
        "freeze": freeze,
        "discovery_stats": disc["stats"],
        "n_verified": len(tactics),
        "n_failed": len(disc["failed"]),
        "novelty_counts": counts,
        "rows": rows,
        "notes": [
            "heldout pool excludes hero/speedroid deck cards from working "
            "pools; frozen before discovery",
            "novelty is classified against pre-R25.9 project inventory; "
            "claims of community novelty are not made",
            "unknown/failed samples are kept in discovery failure list"],
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    P.write_json(P.OUT / "experiments" / "exp_e_unknown.json", out)
    print("E heldout verified=%d novelty=%s %.1fs" % (
        len(tactics), counts, out["elapsed_s"]), flush=True)
    return out
