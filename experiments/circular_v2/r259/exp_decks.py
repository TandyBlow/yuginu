"""Experiment P8: build distinct decks D1-D7 from blank pools."""
import hashlib
import time
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r253 import tactic as T253

from . import build_core as BC, builder_report as BR, composition as CO
from . import deck_verify as DV, handeval as HE, paths as P, recipes as RC
from . import witch_probe as WP


def _h(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def _summary(rec):
    return {
        "ok": rec.get("ok"), "name": rec.get("name"),
        "variant": rec.get("variant"), "pool": rec.get("pool"),
        "target": rec.get("target"), "reason": rec.get("reason"),
        "main": (rec.get("deck") or {}).get("main"),
        "extra": (rec.get("deck") or {}).get("extra"),
        "core_tactics": rec.get("core_tactic_ids"),
        "metrics": {k: round(rec["metrics"][k], 4) for k in
                    ("p_combo", "p_one_card", "p_multi_line", "p_brick",
                     "p_utility", "p_dup_hopt")} if rec.get("ok") else None,
        "hand_classes": rec.get("hand_classes"),
        "tactic_verification": [(r.get("tactic_id"), r.get("ok"),
                                 r.get("mismatch"))
                                for r in rec.get("tactic_verification") or ()],
        "pair_verification": [(r.get("pair"), r.get("ok"), r.get("kind"))
                              for r in rec.get("pair_verification") or ()],
        "outputs": rec.get("outputs"),
        "notes": rec.get("notes"),
        "elapsed_s": rec.get("elapsed_s"),
    }


from .exp_d1 import build_d1  # noqa


def _pick_cross_theme_pair(tactics, index):
    comp = CO.find_compositions(tactics, index=index, max_pairs=200)
    by_id = {t["id"]: t for t in tactics}
    good_kinds = {"A_supply", "B_cost_use", "C_event", "E_route_switch",
                  "F_dead_card", "K_relay"}
    for p in comp["pairs"]:
        if not (set(p["kinds"]) & good_kinds):
            continue
        ta, tb = by_id.get(p["a"]), by_id.get(p["b"])
        if ta is None or tb is None:
            continue
        sa = {s for c in (set(RC.tactic_req(ta)[0]) | RC.tactic_hand(ta))
              for s in C.setcodes(c)}
        sb = {s for c in (set(RC.tactic_req(tb)[0]) | RC.tactic_hand(tb))
              for s in C.setcodes(c)}
        if sa and sb and not (sa & sb):
            return p, ta, tb
    return None, None, None


def run_all(seed=259):
    t0 = time.perf_counter()
    P.ensure(P.OUT / "experiments")
    out = {}
    out["D1"] = _summary(build_d1(seed=seed))
    cache = {}

    def get_disc(pool, target=None, budget=None):
        key = (pool, target)
        if key not in cache:
            idx = BC.load_index(pool)
            b = budget or {"max_starts": 20, "max_plans": 6, "max_verify": 30,
                           "time_limit": 150, "extra_max_verify": 4}
            cache[key] = (idx, BC.discover_pool(idx, target=target, seed=seed,
                                                **b))
        return cache[key]

    idx, disc = get_disc("mixed_500", 36521307)
    r = BC.build_deck(idx, disc["tactics"], "d2_zhanji_maru",
                      variant="primary", seed=seed, target=36521307)
    out["D2"] = _summary(r)
    r2 = BC.build_deck(idx, disc["tactics"], "d2_zhanji_maru_alt",
                       variant="alternate", seed=seed, target=36521307)
    out["D2_alt"] = _summary(r2)

    idx, disc = get_disc("mixed_500", 9396662)
    r = BC.build_deck(idx, disc["tactics"], "d3_icebarrier_kagami",
                      variant="primary", seed=seed, target=9396662)
    out["D3"] = _summary(r)

    idx200, disc200 = get_disc("mixed_200", None)
    r = BC.build_deck(idx200, disc200["tactics"], "d4_mixed200_free",
                      variant="primary", seed=seed)
    out["D4"] = _summary(r)
    r = BC.build_deck(idx200, disc200["tactics"], "d4_mixed200_free_alt",
                      variant="alternate", seed=seed)
    out["D4_alt"] = _summary(r)

    idx500, disc500 = get_disc("mixed_500", None)
    pair, ta, tb = _pick_cross_theme_pair(disc500["tactics"], idx500)
    d5_idx = idx500
    if pair is None:
        d5_idx, disc100 = get_disc("mixed_100", None, budget={
            "max_starts": 16, "max_plans": 6, "max_verify": 12,
            "time_limit": 60, "extra_max_verify": 4})
        pair, ta, tb = _pick_cross_theme_pair(disc100["tactics"], d5_idx)
    if pair is not None:
        r = BC.build_deck(d5_idx, [ta, tb], "d5_cross_theme",
                          variant="primary", seed=seed)
        rs = _summary(r)
        rs["pair"] = {"a": pair["a"], "b": pair["b"],
                      "kinds": pair["kinds"],
                      "fset_verdict": (pair.get("fset") or {}).get("verdict")}
    else:
        rs = {"ok": False, "reason": "no_cross_theme_pair_found",
              "n_tactics": len(disc500["tactics"])}
    out["D5"] = rs

    r = BC.build_deck(idx200, disc200["tactics"], "d6_singleton",
                      variant="primary", max_copies=1, seed=seed)
    out["D6"] = _summary(r)

    r = BC.build_deck(idx500, disc500["tactics"], "d7_utility",
                      variant="utility", seed=seed)
    out["D7"] = _summary(r)

    ok_names = [k for k, v in out.items() if v.get("ok")]
    distinct = {}
    for k, v in out.items():
        if v.get("ok"):
            key = tuple(sorted(v.get("main") or []))
            distinct.setdefault(key, []).append(k)
    doc = {"experiment": "P8_decks", "seed": seed, "decks": out,
           "summary": {"ok_decks": ok_names,
                       "n_ok": len(ok_names),
                       "n_distinct_40card_main": len(distinct),
                       "distinct_groups": list(distinct.values()),
                       "elapsed_s": round(time.perf_counter() - t0, 2)}}
    P.write_json(P.OUT / "experiments" / "exp_decks.json", doc)
    for k, v in out.items():
        print("DECK %-10s ok=%s main=%s core=%s metrics=%s" % (
            k, v.get("ok"), len(v.get("main") or []),
            len(v.get("core_tactics") or []), v.get("metrics")), flush=True)
    print("D summary", doc["summary"], flush=True)
    return doc
