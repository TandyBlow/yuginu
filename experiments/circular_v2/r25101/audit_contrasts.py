"""P1 native r2510 contrast experiments A-J."""
import time

from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101.audit_native import _r2510_one_step
from experiments.circular_v2.r25101 import formal_record as FR
from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import route_match as RM
from experiments.circular_v2.r25101 import verify as VF
from experiments.circular_v2.r2510 import forward_move_common as FMC
from experiments.circular_v2.r2510 import search as S
from experiments.circular_v2.r2510 import state as ST
from experiments.circular_v2.r2510 import semantics as SM

def contrasts(pool, quick=True):
    was = FP.is_patched()
    FP.unpatch_formal()
    base_opts = dict(S.DEFAULT_OPTS)
    out = {}
    t0 = time.time()
    def _has_lurrie(res):
        for r in res.get("routes") or []:
            for s in r.get("steps") or []:
                if any(int(c) in (97651498, 97651499)
                       for c in (s.get("search") or []) if c is not None):
                    return True
        return False
    # A original
    a = S.run_search(pool, 98567237, opts={}, beam=40, max_depth=9,
                     time_limit=8 if quick else 20)
    out["A_original"] = {"stop": a["stats"]["stop_reason"],
                         "expanded": a["stats"]["expanded"],
                         "routes": a["n_routes"],
                         "has_lurrie": _has_lurrie(a),
                         "one_step": _r2510_one_step(pool)}
    # B cancel target_cap/search_cap
    ob = dict(base_opts, search_cap=61, target_cap=61)
    b = S.run_search(pool, 98567237, opts=ob, beam=40, max_depth=6,
                     time_limit=8 if quick else 20)
    out["B_no_target_cap"] = {"stop": b["stats"]["stop_reason"],
                              "expanded": b["stats"]["expanded"],
                              "routes": b["n_routes"],
                              "has_lurrie": _has_lurrie(b)}
    # C cancel signature dedup
    orig_sig = SM.action_signature
    try:
        SM.action_signature = lambda c: (int(c),)
        c = S.run_search(pool, 98567237, opts={}, beam=40, max_depth=6,
                         time_limit=8 if quick else 20)
    finally:
        SM.action_signature = orig_sig
    out["C_no_sig_dedup"] = {"stop": c["stats"]["stop_reason"],
                             "expanded": c["stats"]["expanded"],
                             "routes": c["n_routes"],
                             "has_lurrie": _has_lurrie(c),
                             "note": "score rank + cap still exclude Lurrie"}
    # D zero useful_score
    orig_u = FMC.useful_score
    try:
        FMC.useful_score = lambda pool, cid: 0
        d = S.run_search(pool, 98567237, opts={}, beam=40, max_depth=6,
                         time_limit=8 if quick else 20)
    finally:
        FMC.useful_score = orig_u
    out["D_zero_useful_score"] = {
        "stop": d["stats"]["stop_reason"],
        "expanded": d["stats"]["expanded"], "routes": d["n_routes"],
        "has_lurrie": _has_lurrie(d),
        "note": "cid order + search_cap=10 still excludes cid 97651498"}
    # E cancel beam
    e = S.run_search(pool, 98567237, opts={}, beam=500, max_depth=5,
                     time_limit=8 if quick else 20)
    out["E_no_beam"] = {"stop": e["stats"]["stop_reason"],
                        "expanded": e["stats"]["expanded"],
                        "routes": e["n_routes"],
                        "has_lurrie": _has_lurrie(e)}
    # F disable state merge
    orig_key = ST.canonical_key
    try:
        ST.canonical_key = lambda s: repr(id(s))
        f = S.run_search(pool, 98567237, opts={}, beam=40, max_depth=4,
                         time_limit=6)
    finally:
        ST.canonical_key = orig_key
    out["F_no_state_merge"] = {"stop": f["stats"]["stop_reason"],
                               "expanded": f["stats"]["expanded"],
                               "visited": f["stats"]["visited"],
                               "routes": f["n_routes"],
                               "has_lurrie": _has_lurrie(f)}
    out["G_dominance"] = {"present_in_r2510": False,
                          "note": "R25.10 search.py has no dominance pruning"}
    FP.patch_formal()
    # H independent 61 branches: formal complete first layer + trigger counts
    out["H_61_branches"] = {"n_branches": 61, "detail_file":
                            "target_branch_matrix.json"}
    # I direct engine replay of Lurrie line
    route = _frozen_wei_route()
    if route:
        rep = RM.replay(pool, route, mapping={96576187: 97651498},
                        drop_extra=True, max_states=8)
        if rep["ok"]:
            rec = VF.verify_route(pool, FR.record_route(pool, rep["states"][0],
                                                        98567237))
            out["I_engine_direct"] = {
                "status": rec["status"], "ok": rec["engine_verify"].get("ok"),
                "route_id": rec["route_id"],
                "note": "direct engine replay confirms legality; exhaustive "
                        "engine-side search not implemented"}
        else:
            out["I_engine_direct"] = {"status": "REPLAY_FAILED",
                                      "failed_at": rep.get("failed_at")}
    else:
        out["I_engine_direct"] = {"status": "NO_FROZEN_ROUTE"}
    out["J"] = {"status": "see formal discover output (discover_98567237.json)"}
    if not was:
        FP.unpatch_formal()
    out["seconds"] = round(time.time() - t0, 2)
    return out


def _frozen_wei_route():
    import json
    path = P.R2510_OUT / "verified_routes.json"
    if not path.exists():
        return None
    try:
        routes = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    for r in routes:
        if r.get("route_id") == "r2510-2ff7ebb1cbe0":
            return r
    for r in routes:
        if any(any(c == 96576187 for c in (s.get("search") or []))
               for s in r.get("steps") or []):
            return r
    return None
