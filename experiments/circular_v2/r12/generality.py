"""Generality validation: 12 named card types + fixed-seed stratified sample."""
import json
import random
import sqlite3
import time

from . import common
from .discover import failure_summary
from .retrieve_target import discover

SEED = 20261223
SAMPLE_N = 120
CARDS = [
    {"role": "effect_monster_engine", "card_id": 36521307},
    {"role": "effect_monster_yaosheng", "card_id": 13597785},
    {"role": "trap_archetype", "card_id": 87804365},
    {"role": "ritual_monster", "card_id": 4810828},
    {"role": "fusion_monster", "card_id": 1546123},
    {"role": "synchro_monster", "card_id": 70902743},
    {"role": "xyz_monster", "card_id": 84013237},
    {"role": "link_monster", "card_id": 1861629},
    {"role": "trap_requires_event", "card_id": 36458063},
    {"role": "requires_opponent_action", "card_id": 41420027},
    {"role": "control_change", "card_id": 31036355},
    {"role": "special_win", "card_id": 81171949},
]
SMALL = {"max_options": 4, "max_providers": 40, "max_cards": 20,
         "max_expansions": 600, "time_limit": 3.0, "max_combo": 2,
         "keep_child_options": 1, "max_transform": 0}
MED = {"max_options": 12, "max_providers": 80, "max_cards": 32,
       "max_expansions": 6000, "time_limit": 20.0, "max_combo": 8,
       "keep_child_options": 4, "max_transform": 30}


def _index_stats(cid):
    con = sqlite3.connect(str(common.CACHE / "index_v2.sqlite3"))
    row = con.execute("select json from card where card_id=?", (cid,)).fetchone()
    con.close()
    if not row:
        return {"in_index": False}
    card = json.loads(row[0])
    effs = card.get("effects") or []
    return {
        "in_index": True, "v2_status": card.get("v2_status"),
        "n_effects": len(effs),
        "n_effects_with_req": sum(1 for e in effs if e.get("requirements")),
        "n_effects_with_prov": sum(1 for e in effs if e.get("provisions")),
        "n_requirements": sum(len(e.get("requirements") or ()) for e in effs),
        "n_provisions": sum(len(e.get("provisions") or ()) for e in effs),
        "unresolved_codes": card.get("unresolved") or [],
    }


def _brief(res):
    meta = res.get("meta") or {}
    return {
        "elapsed_sec": meta.get("elapsed_sec"), "rss_mb": meta.get("rss_mb"),
        "expansions": meta.get("expansions"),
        "n_candidates": meta.get("n_candidates_raw"),
        "n_candidates_satisfied": sum(
            1 for c in res.get("candidates") or () if c.get("satisfied")),
        "n_routes": res.get("n_routes_total"),
        "budget_exhausted": meta.get("budget_exhausted"),
        "failure_stages": failure_summary(res),
        "effects": [{"effect_id": e.get("effect_id"), "kind": e.get("kind"),
                     "n_goals": len(e.get("goal_info") or ()),
                     "n_routes": e.get("n_routes")}
                    for e in res.get("effects") or ()],
    }


def _sample_ids():
    con = sqlite3.connect(str(common.CACHE / "index_v2.sqlite3"))
    v2_ids = {r[0] for r in con.execute("select card_id from card")}
    con.close()
    cdb = sqlite3.connect(str(common.ROOT / "cards.cdb"))
    frames = {"monster": [], "spell": [], "trap": []}
    for cid, typ in cdb.execute("select id,type from datas"):
        if cid not in v2_ids:
            continue
        if typ & 1:
            frames["monster"].append(cid)
        elif typ & 2:
            frames["spell"].append(cid)
        elif typ & 4:
            frames["trap"].append(cid)
    cdb.close()
    rng = random.Random(SEED)
    per = SAMPLE_N // 3
    picked = []
    for name in ("monster", "spell", "trap"):
        ids = sorted(frames[name])
        picked.extend((name, cid) for cid in rng.sample(ids, min(per, len(ids))))
    return picked, {k: len(v) for k, v in frames.items()}


def main():
    t0 = time.perf_counter()
    out = {"seed": SEED, "named_cards": [], "sample": {}}
    for item in CARDS:
        cid = item["card_id"]
        st = _index_stats(cid)
        res = discover(cid, depth=2, ret_kwargs=MED)
        out["named_cards"].append({
            "role": item["role"], "card_id": cid,
            "card_name": common.card_name(cid), "index": st,
            "retrieval": _brief(res)})
        print(item["role"], cid, common.card_name(cid),
              st.get("n_effects"), _brief(res)["n_routes"])
    picked, frame_counts = _sample_ids()
    rows = []
    for frame, cid in picked:
        st = _index_stats(cid)
        res = discover(cid, depth=1, ret_kwargs=SMALL)
        b = _brief(res)
        rows.append({"frame": frame, "card_id": cid, "index": st,
                     "retrieval": b})
    n = len(rows)
    agg = {
        "n": n, "frame_counts": frame_counts,
        "cards_in_index": sum(1 for r in rows if r["index"].get("in_index")),
        "total_effects": sum(r["index"].get("n_effects", 0) for r in rows),
        "total_requirements": sum(r["index"].get("n_requirements", 0)
                                  for r in rows),
        "total_provisions": sum(r["index"].get("n_provisions", 0)
                                for r in rows),
        "cards_with_effects": sum(1 for r in rows
                                  if r["index"].get("n_effects", 0) > 0),
        "cards_with_unresolved": sum(1 for r in rows
                                     if r["index"].get("unresolved_codes")),
        "cards_with_routes": sum(1 for r in rows
                                 if r["retrieval"]["n_routes"] > 0),
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    out["sample"] = {"aggregate": agg, "rows": rows}
    common.write_json(common.OUT / "generality.json", out)
    print(json.dumps(agg, ensure_ascii=False))


if __name__ == "__main__":
    main()
