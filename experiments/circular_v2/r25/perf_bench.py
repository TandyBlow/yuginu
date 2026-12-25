"""Benchmark helpers for R25 discovery performance measurements."""
import time

from . import cap_cache as CC
from . import decks_r25 as DR
from . import discover_plan as DP
from . import discover_score as SC
from . import paths
from .discover_accept import Y_ENGINE, Z_ENGINE

BUDGETS = (100, 500, 2000, 10000)


def cases():
    return {
        "zhanji": (paths.OUT / "decks" / "zhanji_r25_40_15.ydk", {
            "yuuwu_single": [36521307, 14558127, 23434538, 59438930, 42141493],
            "five_card_combo": [36521307, 27182739, 17946349, 87804365,
                                74652966],
        }, Z_ENGINE),
        "yaosheng": (paths.OUT / "decks" / "yaosheng_r25_40_15.ydk", {
            "huashi_single": [13597785, 14558127, 23434538, 59438930,
                              42141493],
            "jail_yaosheng_joint": [10266279, 13597785, 56651978,
                                    25661743, 23434538],
        }, Y_ENGINE),
    }


def nat_hands():
    real = paths.read_json(paths.R24_OUT / "real_hands_r24.json")
    return {dn: [r["hand"] for r in real["natural"][dn]]
            for dn in ("zhanji", "yaosheng")}


def _eng_count(ev, emap):
    cards = set(ev["field_cids"]) | set(ev["backrow_cids"]) \
        | set(ev["grave_cids"])
    return len({v for k, v in emap.items() if k in cards})


def extraction_bench():
    meta = list(CC.meta())
    sample = meta[::max(1, len(meta) // 200)][:200]
    CC.clear()
    t0 = time.perf_counter()
    n = sum(1 for c in sample if CC.caps_for(c))
    dt = time.perf_counter() - t0
    return {"cards": len(sample), "elapsed_s": round(dt, 3),
            "per_card_ms": round(dt * 1000 / max(1, len(sample)), 3),
            "cards_with_caps": n}


def natural(decks, nat):
    out = {}
    for dn, hand_list in nat.items():
        deck = DR.read_ydk(decks[dn])
        before = CC.caps_for.cache_info()
        t0 = time.perf_counter()
        rows = []
        for h in hand_list[:100]:
            m = DP.forward_search(deck, h, SC.demand_cards(deck, h, 6), "C",
                                  target_units=6, budget=100)
            rows.append({"reached": m["reached"], "nodes": m["nodes"],
                         "dups": m["duplicates"],
                         "trunc": m["budget_exhausted"],
                         "imp": m["best"]["field_impedance"],
                         "cons_co": (m["constraints"] or {}).get(
                             "co_usable", 0)})
        dt = time.perf_counter() - t0
        after = CC.caps_for.cache_info()
        nodes = sum(r["nodes"] for r in rows)
        out[dn] = {
            "n": len(rows),
            "p_reached": round(sum(r["reached"] for r in rows)
                               / max(1, len(rows)), 4),
            "p_terminal_gt0": round(sum(r["imp"] > 0 for r in rows)
                                    / max(1, len(rows)), 4),
            "max_impedance": max((r["imp"] for r in rows), default=0),
            "mean_impedance": round(sum(r["imp"] for r in rows)
                                    / max(1, len(rows)), 3),
            "mean_co_usable": round(sum(r["cons_co"] for r in rows)
                                    / max(1, len(rows)), 3),
            "budget_exhausted": sum(r["trunc"] for r in rows),
            "duplicates": sum(r["dups"] for r in rows),
            "nodes": nodes, "elapsed_s": round(dt, 3),
            "nodes_per_s": round(nodes / max(dt, 1e-6), 1),
            "cache_hits": after.hits - before.hits,
            "cache_misses": after.misses - before.misses,
        }
    return out


def curve(cases_):
    out = {}
    for dn, (dpath, hs, emap) in cases_.items():
        deck = DR.read_ydk(dpath)
        out[dn] = {}
        seen_terminals = set()
        for b in BUDGETS:
            rows = []
            for hn, hand in hs.items():
                provs = SC.demand_cards(deck, hand, 6)
                for mode in ("A", "B", "C"):
                    p = [] if mode == "A" else provs
                    m = DP.forward_search(deck, hand, p, mode,
                                          target_units=6, budget=b)
                    ev = m["best"]
                    key = (hn, tuple(sorted(ev["field_cids"])),
                           tuple(sorted(ev["backrow_cids"])))
                    is_new = key not in seen_terminals
                    if ev["field_impedance"] > 0:
                        seen_terminals.add(key)
                    rows.append({
                        "hand": hn, "mode": mode, "reached": m["reached"],
                        "imp": ev["field_impedance"],
                        "co": (m["constraints"] or {}).get("co_usable", 0),
                        "nodes": m["nodes"], "dups": m["duplicates"],
                        "trunc": m["budget_exhausted"],
                        "elapsed": m["elapsed_s"],
                        "engine_pieces": _eng_count(ev, emap),
                        "new_terminal": is_new,
                    })
                rev = list(reversed(hand))
                m1 = DP.forward_search(deck, hand, provs, "C", budget=b)
                m2 = DP.forward_search(deck, rev, SC.demand_cards(deck, rev, 6),
                                       "C", budget=b)
                k1 = (tuple(sorted(m1["best"]["field_cids"])),
                      tuple(sorted(m1["best"]["backrow_cids"])))
                k2 = (tuple(sorted(m2["best"]["field_cids"])),
                      tuple(sorted(m2["best"]["backrow_cids"])))
                rows.append({"stability": True, "hand": hn,
                             "same_best": k1 == k2,
                             "same_reached": m1["reached"] == m2["reached"]})
            real = [r for r in rows if not r.get("stability")]
            stab = [r for r in rows if r.get("stability")]
            out[dn][str(b)] = {
                "runs": len(real),
                "reached": sum(r["reached"] for r in real),
                "new_terminals": sum(r["new_terminal"] for r in real),
                "engine_verifications": sum(r["engine_pieces"] for r in real),
                "duplicates": sum(r["dups"] for r in real),
                "rejections_budget": sum(r["trunc"] for r in real),
                "mean_imp": round(sum(r["imp"] for r in real)
                                  / max(1, len(real)), 3),
                "mean_co_usable": round(sum(r["co"] for r in real)
                                        / max(1, len(real)), 3),
                "elapsed_s": round(sum(r["elapsed"] for r in real), 3),
                "stability_same_best": sum(r["same_best"] for r in stab),
                "stability_n": len(stab),
            }
    return out


def competition(cases_):
    out = {}
    for dn, (dpath, hs, _emap) in cases_.items():
        deck = DR.read_ydk(dpath)
        rows = []
        for hn, hand in hs.items():
            m = DP.forward_search(deck, hand, SC.demand_cards(deck, hand, 6),
                                  "C", budget=500)
            con = m["constraints"] or {}
            rows.append({"hand": hn,
                         "plain_field_imp": m["best"]["field_impedance"],
                         "independent_units": con.get("independent_effect_units"),
                         "with_shared_resources_co": con.get("co_usable"),
                         "with_timing_temporal": con.get("temporal"),
                         "with_opponent_events": con.get("opponent_realized"),
                         "with_resolution": con.get("resolved")})
        out[dn] = rows
    return out
