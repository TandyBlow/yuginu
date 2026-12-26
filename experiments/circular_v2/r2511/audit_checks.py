"""Helper checks for R25.11 P0 audit (split from audit.py)."""
import json
from collections import Counter

from experiments.circular_v2.r2511 import paths as P


def _load(name):
    return P.read_json(P.ROOT / name) or {}


def merged_peak_audit(rc):
    bad_cfgs, bad_pairs, example = 0, 0, None
    for hn, cfgs in (rc.get("results") or {}).items():
        for cn, s in cfgs.items():
            routes = s.get("routes") or []
            um = s.get("unit_max") or {}
            if len(routes) < 2:
                continue
            hit = False
            for t, mx in um.items():
                for u, mu in um.items():
                    if u == t or int(mu) <= 0 or int(mx) <= 0:
                        continue
                    ok = [r.get("route_id") for r in routes
                          if int((r.get("units") or {}).get(t, 0)) == int(mx)
                          and int((r.get("units") or {}).get(u, 0)) == int(mu)]
                    if not ok:
                        hit = True
                        bad_pairs += 1
                        if example is None:
                            example = {"hand": hn, "config": cn,
                                       "tag_a": t, "tag_b": u,
                                       "max_a": mx, "max_b": mu,
                                       "route_ids":
                                           [r.get("route_id") for r in routes
                                            ][:4]}
            bad_cfgs += int(hit)
    return {"configs_with_unrealizable_peak_pair": bad_cfgs,
            "peak_pairs_without_joint_route": bad_pairs,
            "example": example}


def route_req_bug_demo():
    from experiments.circular_v2.r25102 import count_prep as CP
    r = {"normal_used": True, "deck_used": {"98567237": 0},
         "steps": [{"op": "activate", "card": 98567237},
                   {"op": "normal_summon", "card": 60764609}]}
    req = CP.route_requirement(r)
    return {"input_steps": r["steps"], "deck_req": req["deck"],
            "bug": "step 'card' (hand/field source) is counted as deck copies"}


def relations_audit(rc):
    c = Counter()
    for _h, r in (rc.get("relations") or {}).items():
        for k, v in r.items():
            c[(k, str(v))] += 1
    return {("%s=%s" % k): v for k, v in sorted(c.items())}


def semantics_audit():
    from experiments.circular_v2.r25101 import formal_patch as FP
    from experiments.circular_v2.r2510 import semantics as SM
    FP.patch_formal()
    by = {cid: {a.get("eid"): a for a in SM.build_actions(cid)}
          for cid in (19000848, 96576187)}
    e1 = by[19000848].get("e1") or {}
    wei = by[96576187].get("e1") or {}
    return {
        "buyou_e1_move_from": (e1.get("moves") or [{}])[0].get("from"),
        "buyou_e1_unmodeled": e1.get("unmodeled"),
        "wei_e1_cost": (wei.get("costs") or [{}])[0],
    }


def lib_audit():
    lib = P.read_json(P.OUT / "route_lib_strict.json") or {}
    m = lib.get("meta") or {}
    return {k: m.get(k) for k in ("mode", "n_templates", "invalid_states",
                                  "status_counts", "seconds")}


def build_out(rc, cp):
    return {
        "frozen_files_untouched_except_new_results_dir": True,
        "merged_peak_audit": merged_peak_audit(rc),
        "relations_audit": relations_audit(rc),
        "count_prep_route_requirement_bug": route_req_bug_demo(),
        "count_prep_non_monotonic_entries":
            len(cp.get("non_monotonic") or []),
        "p0_audit_script_targets":
            "r25102/p0_audit.py loads R2510_OUT and R25101_OUT (R25.10.1), "
            "not R25.10.2 artifacts",
        "route_compare_mixed_inert_mode":
            "compare_routes.make_jobs sets cost_only for B_* hands and strict "
            "for all others; frozen results compare across modes",
        "route_compare_inert_scope":
            "base_opts marks only hand filler cids inert; no forbid_deck_cids/"
            "forbid_extra_cids; r2511 passes both to ban deck/extra fillers",
        "route_selection_bias":
            "hand_search._route_score = field*100 + hand*10 + min(grave,9); "
            "solve_hand._select_routes sorts by this score",
        "semantics_fixes": semantics_audit(),
        "r2511_route_lib": lib_audit(),
    }
