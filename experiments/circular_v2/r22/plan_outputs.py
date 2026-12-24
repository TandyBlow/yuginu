"""Output binding resolution for applying one hyperedge."""
from .plan_state import _add_count, _remove_count, copy_state, state_key
from .plan_reqs import _ss_conflict


def finish_variants(edge, variants):
    results = []
    edge_bindings = edge.get("bindings") or []
    for st, binds in variants:
        if _ss_conflict(edge, st):
            continue
        by_var = {}
        for b in binds:
            if b.get("kind") == "generic_card":
                cnts = b.get("matched_counts") or {
                    c: 1 for c in (b.get("matched") or [])}
                pool = []
                for c, n in sorted(cnts.items()):
                    pool.extend([c] * int(n))
                by_var[b.get("var")] = {"pool": pool, "used": 0,
                                        "matched": []}
        repl = {}
        for bnd in edge_bindings:
            if not str(bnd.get("relation") or "").endswith("_generic"):
                continue
            fv = bnd.get("from_var")
            tv = bnd.get("to_var")
            info = by_var.get(fv)
            if not info or not tv:
                continue
            if info["used"] < len(info["pool"]):
                code = info["pool"][info["used"]]
                info["used"] += 1
                info["matched"].append(code)
            else:
                code = bnd.get("code")
            repl[tv] = {"code": code, "zone": bnd.get("to_zone")}
        outs = []
        for o in edge.get("outputs_detail") or []:
            k = o.get("kind")
            if k == "card":
                cnt = int(o.get("count", 1) or 1)
                code, zone = o.get("code"), o.get("zone")
                rp = repl.get(o.get("var"))
                if rp is not None and rp.get("code") is not None:
                    code, zone = rp["code"], rp.get("zone") or zone
                _add_count(st["cards"].setdefault(zone, {}), code, cnt)
                outs.append({"var": o.get("var"), "kind": k,
                             "code": code, "zone": zone,
                             "count": cnt})
            elif k == "damage":
                amt = int(o.get("amount") or 0)
                st["opp_lp"] -= amt
                st["damage_dealt"] = st.get("damage_dealt", 0) + amt
                outs.append({"var": o.get("var"), "kind": k, "amount": amt})
            elif k == "lp_gain":
                amt = int(o.get("amount") or 0)
                st["lp"] += amt
                outs.append({"var": o.get("var"), "kind": k, "amount": amt})
            elif k == "win_damage":
                outs.append({"var": o.get("var"), "kind": k,
                             "opponent_lp": o.get("opponent_lp")})
            elif k == "card_state":
                outs.append({"var": o.get("var"), "kind": k,
                             "code": o.get("code"), "zone": o.get("zone")})
        for r in edge.get("restrictions") or []:
            if r not in st["restrictions"]:
                st["restrictions"].append(dict(r))
        results.append({
            "state": st,
            "binding": {"inputs": binds, "outputs": outs,
                        "internal_moves": [b for b in
                                           (edge.get("bindings") or [])
                                           if b.get("relation") ==
                                           "internal_move"]},
        })
    return results
