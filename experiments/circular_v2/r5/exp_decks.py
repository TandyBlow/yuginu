"""Section 7: paired deck comparison and defective-deck analysis helpers."""
from collections import Counter

from ..r4.search import run_search
from .criteria import (best_terminal, classify_search, criteria_of,
                       resource_extension_of_best, terminal_summary)

LAPLACIAN = 88021907
ADDED_45 = (89631139, 74677422)


def features_codes(features):
    f = features or {}
    codes = set()
    for k in ("field_codes", "szone_codes", "grave_codes", "removed_codes",
              "overlay_codes", "extra_codes"):
        codes.update(f.get(k) or ())
    for a in f.get("activated") or ():
        if isinstance(a, (list, tuple)) and a and isinstance(a[0], int):
            codes.add(a[0])
    return codes


def evaluate_opening(deck_name, spec, root, corpus, cfg):
    res = run_search(spec, cfg, root=root, corpus=corpus)["result"]
    stats, terms = res["stats"], res.get("terminals", ())
    best = best_terminal(terms)
    best_sum = terminal_summary(best) if best else None
    status = classify_search(stats, terms)
    boards = Counter()
    extra_codes = Counter()
    used_codes = Counter()
    lap_terminals = 0
    for t in terms:
        f = t.get("features") or {}
        codes = features_codes(f)
        used_codes.update(codes)
        if LAPLACIAN in codes:
            lap_terminals += 1
        for c in f.get("extra_codes") or ():
            extra_codes[c] += 1
        boards[(tuple(f.get("field_codes") or ()), tuple(f.get("szone_codes") or ()))] += 1
    return {
        "deck": deck_name, "seed": spec.get("seed"), "hand": list(spec.get("hand", ())),
        "status": status, "best": best_sum,
        "terminals": len(terms), "nodes": stats.get("nodes_explored"),
        "elapsed_sec": stats.get("elapsed_sec"),
        "criteria_counts": {k: sum(1 for t in terms
                                   if criteria_of(t.get("features")).get(k))
                            for k in ("touch", "extension",
                                      "resource_extension", "board")},
        "laplacian_terminals": lap_terminals,
        "top_boards": [{"field": list(k[0]), "szone": list(k[1]), "count": v}
                       for k, v in boards.most_common(5)],
        "top_extra_codes": [{"code": c, "count": n}
                            for c, n in extra_codes.most_common(8)],
        "used_codes": sorted(used_codes),
        "uses_laplacian": LAPLACIAN in used_codes,
        "uses_added_45": sorted(set(ADDED_45) & set(used_codes)),
    }


def aggregate_deck(rows, starter_codes=(), direct_code=None):
    n = len(rows)
    status_counts = Counter((r["status"]["primary"]) for r in rows)
    ext_vals = [bool((r.get("best") or {}).get("criteria", {}).get("extension"))
                for r in rows]
    resource_vals = [resource_extension_of_best(r.get("best")) for r in rows]
    board_vals = [bool((r.get("best") or {}).get("criteria", {}).get("board"))
                  for r in rows]
    touch_vals = [bool((r.get("best") or {}).get("criteria", {}).get("touch"))
                  for r in rows]
    starter_present = [int(any(c in r["hand"] for c in starter_codes))
                       for r in rows]
    bests = [r.get("best") or {} for r in rows]
    act_codes = Counter()
    for b in bests:
        for a in b.get("activated") or ():
            if isinstance(a, (list, tuple)) and a and isinstance(a[0], int):
                act_codes[a[0]] += 1
    def _mean(key, src=bests):
        vals = [x.get(key) for x in src if x.get(key) is not None]
        return sum(vals) / len(vals) if vals else None
    return {
        "n": n, "status_counts": dict(status_counts),
        "extension_found": sum(ext_vals), "extension_rate": sum(ext_vals) / n,
        "resource_extension_found": sum(resource_vals),
        "resource_extension_rate": sum(resource_vals) / n,
        "board_found": sum(board_vals), "board_rate": sum(board_vals) / n,
        "touch_found": sum(touch_vals), "touch_rate": sum(touch_vals) / n,
        "confirmed_failure_extension": sum(
            1 for r, e in zip(rows, ext_vals)
            if not e and r["status"]["confirmed_failure"]),
        "starter_present_rate": sum(starter_present) / n,
        "direct_card_present_rate": (
            sum(1 for r in rows if direct_code in r["hand"]) / n
            if direct_code else None),
        "mean_terminals": sum(r.get("terminals", 0) for r in rows) / n,
        "mean_nodes": sum(r.get("nodes", 0) for r in rows) / n,
        "mean_activation_count": _mean("activation_count"),
        "mean_field_monsters": _mean("field_monsters"),
        "mean_szone_count": _mean("szone_count"),
        "mean_search_count": _mean("search_count"),
        "mean_extra_summon_count": _mean("extra_summon_count"),
        "mean_distinct_cards_accessed": _mean("distinct_cards_accessed"),
        "mean_hand_count": _mean("hand_count"),
        "mean_visible_value": _mean("value", [b.get("visible") or {} for b in bests]),
        "normal_summon_available_rate": (
            sum(1 for b in bests if b.get("normal_summon_available") == 1) / n),
        "activated_top": [{"code": c, "count": k}
                          for c, k in act_codes.most_common(10)],
        "uses_laplacian_rate": sum(1 for r in rows if r.get("uses_laplacian")) / n,
        "added_45_used_any": sorted({c for r in rows for c in r.get("uses_added_45", [])}),
    }


def added_card_tests(deck_name, deck, added_codes, starter_codes, root, corpus,
                     names, cfg):
    from .starter_scan import scan_one
    rows = []
    for code in added_codes:
        single = scan_one(deck_name, code, deck, root, corpus, names, cfg,
                          mode="single")
        pairs = []
        for sc in sorted(starter_codes):
            p = scan_one(deck_name, sc, deck, root, corpus, names, cfg,
                         mode="pair", partner=code)
            usage = p.get("usage") or {}
            pairs.append({
                "starter": sc, "starter_name": names.get(sc),
                "status": p["status"], "criteria": p["criteria"],
                "added_participated": code in features_codes(p.get("best")),
                "normal_summoned": usage.get("normal_summons", []),
                "uses_deck": bool(usage.get("uses_deck")),
            })
        rows.append({"added_code": code, "name": names.get(code),
                     "single": single, "pairs": pairs})
    return rows


def best_isolated(single_rows, search_rows):
    participated = set()
    for r in search_rows:
        participated.update(r.get("used_codes", ()))
    single_by = {}
    for r in single_rows:
        c = r["code"]
        cl = dict(r["classification"])
        cl["name"] = r.get("name")
        single_by[c] = cl
        if cl.get("single_extension_empty") or cl.get("touch_empty"):
            participated.add(c)
    isolated = []
    for c, cl in single_by.items():
        if c not in participated and cl.get("kind") == "no_touch":
            isolated.append({"code": c, "name": cl.get("name")})
    return {"participated_codes": sorted(participated),
            "isolated_unobserved_codes": isolated,
            "single_kinds": Counter(cl.get("kind") for cl in single_by.values())}
