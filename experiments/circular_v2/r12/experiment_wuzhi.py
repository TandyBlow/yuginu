"""E1-E5 independent discovery experiment for target card 魔女的一击 (generic search)."""
import json
import sqlite3
import time
from collections import defaultdict

from . import common
from .discover import failure_summary
from .retrieve_target import discover, _route_rank
from .wuzhi_e1 import full_index_e1, event_names_from_analysis
from .wuzhi_cands import _cand_direct, _cand_transforms, _route_brief

TARGET = 36458063
CONFIG = {
    "depth": 3,
    "seed": 0,
    "max_options": 24,
    "max_providers": 120,
    "max_cards": 40,
    "max_expansions": 30000,
    "time_limit": 180.0,
    "max_combo": 16,
    "keep_child_options": 8,
    "max_transform": 60,
}


def _target_events(res):
    out = {}
    for e in res.get("effects") or ():
        for gi in e.get("goal_info") or ():
            g = gi.get("goal") or {}
            if g.get("kind") in ("event", "event_any"):
                out[gi["goal_key"]] = {"effect_id": e.get("effect_id"),
                                       "goal": g}
    return out


def analyze(res):
    ev_keys = _target_events(res)
    cands = res.get("candidates") or []
    direct = _cand_direct(cands, ev_keys)
    transforms = _cand_transforms(cands, ev_keys)
    routes = res.get("routes") or []
    by_flag = {k: [] for k in ("E1_opportunity", "E2_own_proactive",
                               "E3_no_opponent_deck_dep",
                               "E4_no_opponent_choice",
                               "E5_resource_or_turn_reduction")}
    for r in routes:
        for k in by_flag:
            if (r.get("flags") or {}).get(k):
                by_flag[k].append(_route_brief(r))
    trap_providers = []
    seen = set()
    for c in cands:
        if c.get("satisfied") and (c.get("goal") or {}).get("kind") == \
                "trap_ready":
            p = c.get("provider") or {}
            k = (p.get("card_id"), p.get("effect_id"))
            if k not in seen:
                seen.add(k)
                trap_providers.append({
                    "card_id": k[0], "card_name": p.get("card_name"),
                    "effect_id": k[1], "provision": p.get("provision"),
                    "metrics": c.get("metrics"),
                    "rule": c.get("rule"), "span": c.get("span")})
    return {
        "target_events": [{"goal_key": k, **v}
                          for k, v in ev_keys.items()],
        "E1_direct_opponent_providers": direct,
        "E1_count_distinct_effects": len(direct),
        "E1_count_distinct_cards": len({x["card_id"] for x in direct}),
        "E2_our_proactive_transform_combos": len(transforms),
        "E2_transform_evidence": [
            {"cards": [r["records"][0].get("card_id"),
                       (r["records"][0].get("provider") or {}).get("card_id"),
                       (r["records"][0].get("transform") or {}).get("card_id")],
             "notes": sorted(r["notes"]),
             "n_records": len(r["records"])}
            for r in transforms[:120]],
        "routes_by_flag": {k: v for k, v in by_flag.items()},
        "route_flag_counts": {k: len(v) for k, v in by_flag.items()},
        "trap_ready_providers": trap_providers,
        "failure_stages": failure_summary(res),
        "meta": res.get("meta"),
        "n_routes": len(routes),
    }


def freeze_info():
    v2 = common.connect_v2()
    meta = common.v2_build_meta(v2)
    v2.close()
    row = None
    idx = common.CACHE / "index_v2.sqlite3"
    if idx.exists():
        con = sqlite3.connect(str(idx))
        try:
            row = dict(con.execute(
                "select key,value from meta where key in "
                "('extractor_version','build_zip_hash','counts_json',"
                "'elapsed_sec')").fetchall())
        finally:
            con.close()
    return {"target": TARGET, "config": CONFIG, "v2_meta": meta,
            "index_meta": row, "frozen_at": time.strftime("%Y-%m-%d %H:%M:%S")}


def main():
    fz = freeze_info()
    common.write_json(common.OUT / "wuzhi_freeze.json", fz)
    res = discover(TARGET, depth=CONFIG["depth"], ret_kwargs={
        k: CONFIG[k] for k in (
            "max_options", "max_providers", "max_cards", "max_expansions",
            "time_limit", "max_combo", "keep_child_options",
            "max_transform")})
    res["cli"] = {"seed": CONFIG["seed"], "config": CONFIG}
    common.write_json(common.OUT / "wuzhi_discover_d3.json", res)
    ana = analyze(res)
    e1_full = full_index_e1(event_names_from_analysis(ana["target_events"]))
    common.write_json(common.OUT / "wuzhi_E1_full_index.json", e1_full)
    ana["E1_full_index"] = {k: v for k, v in e1_full.items()
                            if k != "items"}
    common.write_json(common.OUT / "wuzhi_analysis.json", ana)
    table = []
    for r in ana["routes_by_flag"]["E4_no_opponent_choice"]:
        table.append({"class": "E4", "effect_id": r["effect_id"],
                      "providers": ";".join(str(x) for x in r["providers"]),
                      "explanation_zh": r["explanation_zh"]})
    for r in ana["routes_by_flag"]["E3_no_opponent_deck_dep"]:
        table.append({"class": "E3", "effect_id": r["effect_id"],
                      "providers": ";".join(str(x) for x in r["providers"]),
                      "explanation_zh": r["explanation_zh"]})
    for r in ana["routes_by_flag"]["E2_own_proactive"]:
        table.append({"class": "E2", "effect_id": r["effect_id"],
                      "providers": ";".join(str(x) for x in r["providers"]),
                      "explanation_zh": r["explanation_zh"]})
    common.write_csv(common.OUT / "wuzhi_routes.csv", table,
                     fields=["class", "effect_id", "providers",
                             "explanation_zh"])
    print(json.dumps({
        "meta": ana["meta"],
        "E1_distinct_effects": ana["E1_count_distinct_effects"],
        "E1_distinct_cards": ana["E1_count_distinct_cards"],
        "E1_full_index": ana["E1_full_index"],
        "E2_transform_combos": ana["E2_our_proactive_transform_combos"],
        "route_flag_counts": ana["route_flag_counts"],
        "trap_ready_providers": len(ana["trap_ready_providers"]),
        "n_routes": ana["n_routes"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
