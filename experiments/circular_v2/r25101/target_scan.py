"""P3 full first-layer scan of the 61 legal search targets (A-F)."""
import time

from experiments.circular_v2.r25101 import formal_apply as FA
from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_record as FR
from experiments.circular_v2.r25101 import formal_search as FS
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import verify as VF
from experiments.circular_v2.r2510 import state as ST


def search_filter(pool, target=98567237):
    for a in pool.actions(int(target)):
        if a.get("eid") != "e1":
            continue
        for m in a.get("moves") or ():
            if m.get("op") == "search":
                return m.get("filter") or {}
    return {}


def all_targets(pool, target=98567237):
    flt = search_filter(pool, target)
    return sorted({int(c) for c in pool.query(flt, zone="DECK")}), flt


from experiments.circular_v2.r25101.target_scan_ops import (
    _e1_moves, _legal_actions, _scenario_a, _scenario_b, _scenario_c,
    _scenario_e, _scenario_f)



def _row(pool, cid, opts, target=98567237):
    f = pool.feat(cid)
    A = _scenario_a(pool, cid, opts, target)
    B = _scenario_b(pool, cid, opts, target)
    C = _scenario_c(pool, cid, opts, target)
    E = _scenario_e(pool, cid, opts, target)
    F = _scenario_f(pool, cid, opts, target)
    trig = []
    for a in f["actions"]:
        if a.get("tkind") == "grave" or "丢弃" in (a.get("text") or ""):
            trig.append({"eid": a.get("eid"), "kind": a.get("kind"),
                         "events": a.get("events"),
                         "ops": [m.get("op") for m in a.get("moves") or ()],
                         "unmodeled": a.get("unmodeled") or []})
    a0 = A[0] if A else {}
    at = a0.get("after_trigger") or {}
    row = {
        "cid": int(cid), "name": f["name"], "attr": f["attr"],
        "race": f["race"], "level": f["level"], "type": f["type"],
        "setcodes": f["setcodes"], "desc": f.get("desc"),
        "searchable": True, "activatable": bool(_e1_moves(
            FS.make_initial(target), pool, opts, cid, target)),
        "discardable_A": bool(A), "discard_payoff": trig,
        "auto_trigger": bool(a0.get("pending") and any(
            int(p["cid"]) == int(cid) for p in a0.get("pending") or ())),
        "forced_trigger": bool(any(
            int(p["cid"]) == int(cid) and p.get("forced")
            for p in (a0.get("pending") or ()))),
        "pending_after_A": a0.get("pending"),
        "self_special": bool(at.get("field")),
        "reaches_grave": bool(at.get("grave")),
        "B_other_discard_keep_target": bool(B),
        "C_target_already_in_hand": bool(C),
        "normal_summonable": bool(f.get("normal_summonable")),
        "preserves_normal_summon": bool(at.get("field")) or bool(
            B and f.get("normal_summonable")),
        "hand_actions": f.get("hand_actions"), "gy_actions": f.get("gy_actions"),
        "field_actions": f.get("field_actions"),
        "D_all_copies_in_hand": "UNSUPPORTED: deck copy limit not modeled",
        "E_gy_legal": E,
        "F_field": F,
        "enters_other_expansion": bool(F.get("extra_counts")),
        "extra_material_roles": F.get("extra_counts"),
        "gained_abilities": sorted(set(
            [a.get("eid") for a in f["actions"] if a.get("tkind") is None]
            + [a.get("eid") for a in f["actions"]
               if a.get("tkind") == "grave"]
            + [a.get("eid") for a in f["actions"]
               if a.get("tkind") == "summon"])),
        "unknowns": sorted({u for a in f["actions"]
                            for u in (a.get("unmodeled") or ())}),
        "verified_depth": 1,
        "_state_A": a0.get("_state"),
        "_state_B": (B[0].get("_state") if B else None),
    }
    return row


def run_scan(pool, target=98567237, verify=True, limit=None):
    FP.patch_formal()
    opts = FP.formal_opts()
    cands, flt = all_targets(pool, target)
    if limit:
        cands = cands[:int(limit)]
    rows = []
    for cid in cands:
        rows.append(_row(pool, cid, opts, target))
    if verify:
        for row in rows:
            st = row.pop("_state_A", None)
            row.pop("_state_B", None)
            if st is None:
                row["engine"] = {"status": FK.NOT_ATTEMPTED}
                continue
            rec = FR.record_route(pool, st, target, experiment="target_scan")
            v = VF.verify_route(pool, rec)
            row["engine"] = {
                "status": v["status"], "ok": bool(
                    v["engine_verify"].get("ok")),
                "failure": VF._failure(v["engine_verify"]),
                "route_id": rec["route_id"]}
            row["route_steps"] = rec["steps"]
    else:
        for row in rows:
            row.pop("_state_A", None)
            row.pop("_state_B", None)
    from experiments.circular_v2.r2510 import semantics as SM
    counts_extra = {
        "distinct_card_ids": len({r["cid"] for r in rows}),
        "distinct_names": len({r["name"] for r in rows}),
        "distinct_action_signatures": len({
            SM.action_signature(r["cid"]) for r in rows}),
    }
    return {"target": int(target), "search_filter": flt,
            "n_targets": len(cands), "rows": rows,
            "identity_stats": counts_extra,
            "counts": {
                "searchable": sum(r["searchable"] for r in rows),
                "discardable_A": sum(r["discardable_A"] for r in rows),
                "auto_trigger": sum(r["auto_trigger"] for r in rows),
                "forced_trigger": sum(r["forced_trigger"] for r in rows),
                "self_special": sum(r["self_special"] for r in rows),
                "normal_summonable": sum(r["normal_summonable"] for r in rows),
                "B": sum(r["B_other_discard_keep_target"] for r in rows),
                "C": sum(r["C_target_already_in_hand"] for r in rows),
                "enters_other_expansion": sum(
                    r["enters_other_expansion"] for r in rows),
                "verified": sum(1 for r in rows if (
                    r.get("engine") or {}).get("ok")),
            }}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    from experiments.circular_v2.r2510 import pool as PL
    pool = PL.load_pool("all")
    t0 = time.time()
    res = run_scan(pool, verify=args.verify, limit=args.limit)
    res["seconds"] = round(time.time() - t0, 2)
    P.write_json("target_branch_matrix.json", res)
    print("targets=%d counts=%s sec=%.1f" % (
        res["n_targets"], res["counts"], res["seconds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())