"""V2 semantic vs raw-Lua static baseline comparison (A/B/C, same pool/target)."""
import json
import sqlite3
import time
from collections import Counter

from . import common
from .index_build import connect_index, flatten_atoms
from .raw_lua import build_index as build_raw
from .retrieve_target import discover

TARGET = 36458063
DEPTH = 2
RET = {"max_options": 16, "max_providers": 80, "max_cards": 40,
       "max_expansions": 10000, "time_limit": 30.0, "max_combo": 8,
       "keep_child_options": 4, "max_transform": 30}
KNOWN_IDS = [41420027, 29762407, 31036355, 79473793, 47297616]


def _db_stats(path):
    con = sqlite3.connect(path)
    cards = con.execute("select count(*) from card").fetchone()[0]
    prov = con.execute("select kind,count(*) from provision group by kind"
                       ).fetchall()
    req = con.execute("select kind,count(*) from requirement group by kind"
                      ).fetchall()
    rows = con.execute("select json from card").fetchall()
    con.close()
    effects = with_req = with_prov = handler_missing = 0
    for (blob,) in rows:
        card = json.loads(blob)
        for e in card.get("effects") or ():
            effects += 1
            with_req += bool(e.get("requirements"))
            with_prov += bool(e.get("provisions"))
            for body in (e.get("handlers") or {}).values():
                if isinstance(body, str) and not body:
                    handler_missing += 1
    return {"cards": cards, "effects": effects,
            "effects_with_requirement": with_req,
            "effects_with_provision": with_prov,
            "handler_bodies_missing": handler_missing,
            "provision_kinds": dict(prov), "requirement_kinds": dict(req),
            "provisions_total": sum(n for _, n in prov),
            "requirements_total": sum(n for _, n in req)}


def _probe(path):
    con = sqlite3.connect(path)
    checks = {
        "shenzhi_negate_summon": con.execute(
            "select count(*) from provision where card_id=41420027 and "
            "kind='capability' and name='negate_summon'").fetchone()[0] > 0,
        "temple_trap_same_turn": con.execute(
            "select count(*) from provision where card_id=29762407 and "
            "kind='capability' and name='trap_same_turn'").fetchone()[0] > 0,
        "force_swap_control": con.execute(
            "select count(*) from provision where card_id=31036355 and "
            "kind='op' and name in ('control_change','control_swap')"
        ).fetchone()[0] > 0,
        "ice_negate": con.execute(
            "select count(*) from provision where card_id=79473793 and "
            "kind='capability' and name like 'negate%'").fetchone()[0] > 0,
        "wuzhi_event_opponent": con.execute(
            "select count(*) from requirement where card_id=36458063 and "
            "kind='event' and name in ('EVENT_SUMMON_NEGATED',"
            "'EVENT_SPSUMMON_NEGATED')").fetchone()[0] > 0,
    }
    con.close()
    return checks


def build_combined(out_path=None):
    out_path = out_path or (common.CACHE / "index_combined.sqlite3")
    v2 = sqlite3.connect(str(common.CACHE / "index_v2.sqlite3"))
    raw = sqlite3.connect(str(common.CACHE / "index_raw.sqlite3"))
    raw_cards = {cid: json.loads(blob) for cid, blob in
                 raw.execute("select card_id,json from card")}
    idx = connect_index(out_path)
    idx.executescript("delete from card; delete from provision;"
                      "delete from requirement;")
    for cid, status, blob in v2.execute(
            "select card_id,status,json from card order by card_id"):
        card = json.loads(blob)
        rcard = raw_cards.get(cid) or {}
        by_id = {e.get("effect_id"): e for e in card.get("effects") or ()}
        for reff in rcard.get("effects") or ():
            eid = reff.get("effect_id")
            if eid in by_id:
                dst = by_id[eid]
                for key in ("requirements", "provisions"):
                    have = {json.dumps(x, sort_keys=True, default=str)
                            for x in dst.get(key) or ()}
                    for atom in reff.get(key) or ():
                        sig = json.dumps(atom, sort_keys=True, default=str)
                        if sig not in have:
                            have.add(sig)
                            dst.setdefault(key, []).append(atom)
            else:
                card.setdefault("effects", []).append(reff)
        idx.execute("insert into card values(?,?,?,?)",
                    (cid, "", status, json.dumps(card, ensure_ascii=False)))
        rows_p, rows_r = [], []
        for direction, eid, kind, name, atom in flatten_atoms(card):
            row = (cid, eid, kind, name, direction,
                   json.dumps(atom, ensure_ascii=False, default=str))
            (rows_p if direction == "provision" else rows_r).append(row)
        idx.executemany("insert into provision values(?,?,?,?,?,?)", rows_p)
        idx.executemany("insert into requirement values(?,?,?,?,?,?)", rows_r)
    idx.commit()
    idx.close()
    v2.close()
    raw.close()
    return str(out_path)


def main():
    t0 = time.perf_counter()
    if not (common.CACHE / "index_raw.sqlite3").exists():
        build_raw()
    build_combined()
    out = {"target": TARGET, "depth": DEPTH, "retrieval_config": RET,
           "sources": {}, "probes": {}}
    for label, path in (("A_raw_lua", common.CACHE / "index_raw.sqlite3"),
                        ("B_v2", common.CACHE / "index_v2.sqlite3"),
                        ("C_combined", common.CACHE / "index_combined.sqlite3")):
        stats = _db_stats(str(path))
        probes = _probe(str(path))
        rk = dict(RET, index_path=str(path))
        res = discover(TARGET, depth=DEPTH, ret_kwargs=rk)
        meta = res.get("meta") or {}
        cands = res.get("candidates") or []
        prov_cards = {c.get("card_id") for c in cands if c.get("satisfied")}
        routes = res.get("routes") or []
        route_cards = {pid.split(":")[0] for r in routes
                       for pid in (r.get("providers") or ())
                       if isinstance(pid, str) and ":" in pid}
        out["sources"][label] = {
            "db_stats": stats, "known_probes": probes,
            "retrieval": {"elapsed_sec": meta.get("elapsed_sec"),
                          "rss_mb": meta.get("rss_mb"),
                          "expansions": meta.get("expansions"),
                          "n_candidates": meta.get("n_candidates_raw"),
                          "n_candidates_satisfied": sum(
                              1 for c in cands if c.get("satisfied")),
                          "n_routes": res.get("n_routes_total"),
                          "budget_exhausted": meta.get("budget_exhausted"),
                          "known_provider_in_candidates": {
                              str(cid): cid in prov_cards
                              for cid in KNOWN_IDS},
                          "known_provider_in_routes": {
                              str(cid): cid in route_cards
                              for cid in KNOWN_IDS}},
        }
        print(label, json.dumps(out["sources"][label]["retrieval"],
                                ensure_ascii=False))
    out["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    common.write_json(common.OUT / "v2_vs_lua.json", out)
    print("wrote v2_vs_lua.json", out["elapsed_sec"])


if __name__ == "__main__":
    main()
