"""Build and load frozen R25.6 candidate pools."""
import random

from experiments.circular_v2.r251 import cards as C

from . import paths as P, pools_extra as PE, pools_parts as PP


def _sample(cands, n, seed, exclude):
    cs = sorted(set(int(c) for c in cands) - set(int(x) for x in exclude))
    rng = random.Random(int(seed))
    rng.shuffle(cs)
    return cs[:int(n)]


def _compose(name, target, quotas, seed, use_ydk=True, use_frozen=True):
    chosen, counts = [], {}
    def add(tag, cids):
        added = 0
        for c in cids:
            c = int(c)
            if c not in chosen and len(chosen) < target:
                chosen.append(c)
                added += 1
        counts[tag] = counts.get(tag, 0) + added
    math = PP.mathmech_main()
    add("mathmech_identity", _sample(math, min(len(math), quotas["math"]),
                                     seed, chosen))
    add("cyberse_support_spell_trap",
        _sample(PP.support_st_cids(), quotas["support_st"], seed + 1, chosen))
    union = PP.deck_union_cids() if use_ydk else set()
    if use_ydk:
        rel = [int(r[0]) for r in PP.main_indexed()
               if int(r[0]) in union
               and (PP.setcode_lane(r[5], 0x132) or int(r[3]) == 16777216
                    or int(r[0]) in math)]
        add("deck_union_relevant",
            _sample(rel, quotas["union"], seed + 2, chosen))
    add("cyberse_support_text_monster",
        _sample(PP.support_monster_cids(), quotas["support_mon"], seed + 3,
                chosen))
    add("cyberse_lv14_identity",
        _sample(PP.cyberse_lv14(), quotas["cyberse"], seed + 4, chosen))
    ht_short = PP.handtrap_shortlist()
    if use_ydk and quotas["ht_union"] > 0:
        ht_union = [c for c in ht_short if c in union]
        add("handtrap_deck_union",
            PP.confirmed_handtraps(ht_union, quotas["ht_union"], seed + 5,
                                   attempts=len(ht_union)))
    used_ht = counts.get("handtrap_deck_union", 0)
    add("handtrap_identity",
        PP.confirmed_handtraps(ht_short, max(0, quotas["handtrap"] - used_ht),
                               seed + 6, attempts=70))
    add("tech_identity",
        _sample(PP.tech_shortlist(), quotas["tech"], seed + 7, chosen))
    if use_frozen:
        add("cross_series_component",
            _sample(PP.frozen_pool_main(), quotas["frozen"], seed + 8,
                    chosen))
    distract = PP.distractor_pool(seed + 9)
    add("random_distractor", _sample(distract, max(0, target - len(chosen)),
                                     seed + 10, chosen))
    if len(chosen) < target:
        add("random_distractor", _sample(
            PP.cyberse_lv14() + PP.support_text_cids(), target - len(chosen),
            seed + 11, chosen))
    return chosen[:target], counts


def build_pool(name, seed=256):
    if name == "small":
        main, counts = _compose(
            name, 72, {"math": 12, "support_st": 17, "union": 4,
                       "support_mon": 4, "cyberse": 6, "ht_union": 6,
                       "handtrap": 10, "tech": 6, "frozen": 2},
            seed, use_ydk=True, use_frozen=True)
    elif name == "medium":
        main, counts = _compose(
            name, 150, {"math": 12, "support_st": 17, "union": 6,
                        "support_mon": 8, "cyberse": 36, "ht_union": 10,
                        "handtrap": 18, "tech": 16, "frozen": 12},
            seed, use_ydk=True, use_frozen=True)
    elif name == "independent":
        main, counts = _compose(
            name, 76, {"math": 12, "support_st": 17, "union": 0,
                       "support_mon": 5, "cyberse": 18, "ht_union": 0,
                       "handtrap": 8, "tech": 8, "frozen": 0},
            seed, use_ydk=False, use_frozen=False)
    else:
        raise ValueError("unknown pool: %s" % name)
    extra = PE.extra_candidates(seed=seed + 100)
    rec = {
        "schema": "r256_pool_v1", "name": name, "seed": int(seed),
        "main_cids": sorted(int(c) for c in main),
        "extra_cids": sorted(int(c) for c in extra),
        "main_count": len(main), "extra_count": len(extra),
        "source_counts": dict(counts),
        "main_includes_extra": any(C.is_extra(int(c)) for c in main),
        "extra_all_extra": all(C.is_extra(int(c)) for c in extra),
        "selection": ("DB identity/Cyberse/Mathmech queries + Lua-V2 "
                      "profile flags + seeded distractors"
                      + (" + YDK cid-union (counts and labels stripped)"
                         if name != "independent" else "")),
        "ydk_union_used": name != "independent",
        "no_original_counts": True, "no_original_order": True,
        "no_deck_source_labels": True,
    }
    rec["sha256_main"] = P.canonical_sha(rec["main_cids"])
    rec["sha256_extra"] = P.canonical_sha(rec["extra_cids"])
    return rec


def build_all(seed=256):
    P.ensure(P.POOL_DIR)
    out = {}
    for name in ("small", "medium", "independent"):
        rec = build_pool(name, seed=seed)
        P.write_json(P.POOL_DIR / ("%s.json" % name), rec)
        out[name] = rec
    return out


def load_pool(ref):
    if ref in ("small", "medium", "independent"):
        p = P.POOL_DIR / ("%s.json" % ref)
    else:
        p = P.Path(ref)
    if not p.exists():
        if ref in ("small", "medium", "independent"):
            rec = build_pool(ref, seed=256)
            P.write_json(p, rec)
            return rec
        raise FileNotFoundError(str(p))
    raw = P.read_json(p)
    return normalize_pool(raw)


def normalize_pool(raw):
    if "main_cids" in raw:
        return raw
    if "cids" in raw:
        return {"name": raw.get("name", "custom"), "main_cids": raw["cids"],
                "extra_cids": raw.get("extra_cids") or [],
                "source_counts": {}, "schema": "r256_pool_v1"}
    if "cards" in raw:
        return {"name": "custom", "main_cids": [int(c["cid"]) for c in
                                               raw["cards"]], "extra_cids": [],
                "source_counts": {}, "schema": "r256_pool_v1"}
    raise ValueError("unrecognized pool format")


def isolation_check(pool):
    bad = []
    for k in ("main_cids", "extra_cids"):
        for c in pool.get(k) or ():
            if isinstance(c, dict) or not isinstance(c, int):
                bad.append("non-int:%s" % k)
    for k in ("counts", "copies", "deck_sources", "source", "decks",
              "human_rating", "order"):
        if k in pool:
            bad.append("forbidden_field:%s" % k)
    return {"ok": not bad, "bad": bad}
