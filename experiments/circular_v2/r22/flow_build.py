"""Assemble tactic resource factors P,C,O,R,B from flow simulation."""
from collections import Counter

from . import card_meta as CM
from . import material_rules as MR
from . import resources as RS
from . import state_view as SV
from .flow_sim import simulate


def _req_patterns(code, zone):
    return [p for p in CM.patterns(code) if not p.startswith("card:")] + \
        [f"zone:{zone}"]


def _card_req(code, zone, count, consume):
    return {
        "kind": "card", "code": code, "zone": zone, "count": int(count),
        "consume": bool(consume), "name": CM.name(code),
        "patterns": _req_patterns(code, zone), "patterns_exact":
        ["card:" + str(code), f"zone:{zone}"],
    }


def _req_key(r):
    return (r.get("kind"), r.get("code"), r.get("zone"),
            tuple(r.get("patterns") or []), bool(r.get("consume")),
            r.get("key"))


def build_factors(trace, a, b, viewer, ops):
    sim = simulate(trace, a, b, viewer, ops)
    before, after = sim["before"], sim["after"]
    reqs = []
    mat_groups = sim.get("material_groups") or []
    mat_cons = Counter()
    for g in mat_groups:
        for zc in set(tuple(x) for x in (g.get("covered") or [])):
            mat_cons[zc] = sim["init_consumed"].get(zc, 0)
    keys_all = set(sim["ext_refs_max"]) | set(sim["init_consumed"])
    for (zone, code) in sorted(keys_all):
        init_n = sim["pool_init"][zone].get(code, 0)
        if init_n <= 0:
            continue
        maxref = sim["ext_refs_max"].get((zone, code), 0)
        used = sim["init_consumed"].get((zone, code), 0)
        gen_cons = sim["generic_consumed"].get((zone, code), 0)
        mcons = min(mat_cons.get((zone, code), 0), max(0, used - gen_cons))
        nonmat_cons = max(0, used - gen_cons - mcons)
        need = min(init_n, max(maxref, nonmat_cons))
        if need <= 0:
            continue
        if nonmat_cons > 0:
            c = min(nonmat_cons, need)
            reqs.append(_card_req(code, zone, c, True))
            if need > c:
                reqs.append(_card_req(code, zone, need - c, False))
        else:
            reqs.append(_card_req(code, zone, need, False))
    for g in mat_groups:
        mat = g.get("material_rule") or {}
        cov = set(tuple(x) for x in (g.get("covered") or []))
        ext_count = sum(sim["init_consumed"].get(zc, 0) for zc in sorted(cov))
        if ext_count <= 0:
            continue
        for r in MR.generic_material_req(mat, used_count=ext_count):
            r["evidence"] = {
                "source": "material_rule", "text": mat.get("text"),
                "source_card": mat.get("source")}
            r["material_rule"] = mat
            reqs.append(r)
    # generic requirements merged by pattern/zone/consume
    gmap = {}
    for g in sim["generic_items"]:
        pats = tuple(sorted(set(g.get("patterns") or [])))
        key = (g.get("zone"), pats, bool(g.get("consume")),
               (g.get("material_rule") or {}).get("kind"),
               g.get("link_rating"), bool(g.get("same_level")))
        if key not in gmap:
            gmap[key] = {
                "kind": "generic_card", "zone": g.get("zone"),
                "patterns": list(pats), "count": 0,
                "consume": bool(g.get("consume")),
                "evidence": g.get("evidence") or {},
                "material_rule": g.get("material_rule"),
            }
            if g.get("link_rating"):
                gmap[key]["link_rating"] = int(g["link_rating"])
            if g.get("same_level"):
                gmap[key]["same_level"] = True
        gmap[key]["count"] += int(g.get("count") or 0)
    reqs.extend(gmap.values())
    for code, n in sorted(sim["deck_req"].items()):
        reqs.append({
            "kind": "deck_card", "code": code, "zone": "deck",
            "count": int(n), "consume": True, "name": CM.name(code),
            "patterns": ["card:" + str(code), "zone:deck"],
        })
    if sim["deck_random_count"] > 0:
        reqs.append({
            "kind": "deck_count", "zone": "deck",
            "count": int(sim["deck_random_count"]), "consume": True,
        })
    if sim["normal_summon"]:
        reqs.append({"kind": "normal_summon", "count": 1,
                     "consume": True})
    lp = RS.lp_deltas(before, after, viewer)
    if lp["lp_paid"] > 0:
        reqs.append({"kind": "lp", "amount": int(lp["lp_paid"]),
                     "consume": True})
    hopt_keys = set()
    for act in sim["activations"]:
        key = act.get("hopt_key")
        if key and key not in hopt_keys:
            hopt_keys.add(key)
            reqs.append({
                "kind": "effect_use", "key": key, "code": act.get("code"),
                "desc": act.get("desc"), "consume": True,
            })
    # merge duplicate card reqs (same code/zone/consume)
    merged = {}
    for r in reqs:
        k = _req_key(r)
        if k in merged and r.get("kind") == "card":
            merged[k]["count"] += r["count"]
        else:
            merged[k] = r
    reqs = list(merged.values())
    for i, r in enumerate(reqs):
        if r.get("kind") in ("card", "generic_card", "deck_card",
                             "deck_count"):
            r["var"] = f"v{i}"
    P = [r for r in reqs if not r.get("consume")]
    C = [r for r in reqs if r.get("consume")]
    # outputs
    mv = RS.diff_zones(before, after)
    O = []
    for e in mv["produced"]:
        code, zone = e["code"], e["zone"]
        srcs = sim["produced_sources"].get(f"{zone}|{code}") or ["unknown"]
        rt_atk = None
        if zone in ("mzone", "szone"):
            for c in (after["own"].get(zone) or []):
                if c.get("code") == code and c.get("atk") is not None:
                    rt_atk = c.get("atk")
                    break
        res = RS.card_resource(code, zone, e.get("position"), extra={
            "count": e.get("count", 1), "sources": srcs,
            "source_zone": srcs[0] if srcs else "unknown",
            "from_deck": any(x.startswith("deck") for x in srcs),
            "atk_runtime": rt_atk,
        })
        O.append(res)
    for m in mv["modified"]:
        O.append({"kind": "card_state", "code": m["code"],
                  "zone": m["zone"], "name": CM.name(m["code"]),
                  "before": m["before"], "after": m["after"]})
    if lp["damage_dealt"] > 0:
        O.append({"kind": "damage", "to": "opponent",
                  "amount": int(lp["damage_dealt"])})
    if lp["lp_gained"] > 0:
        O.append({"kind": "lp_gain", "amount": int(lp["lp_gained"])})
    try:
        opp_lp = (after.get("lp") or [0, 0])[1 - viewer]
    except Exception:
        opp_lp = None
    if opp_lp is not None and int(opp_lp) <= 0:
        O.append({"kind": "win_damage", "opponent_lp": int(opp_lp)})
    for j, o in enumerate(O):
        o["var"] = f"o{j}"
    # restrictions
    act_codes = [a.get("code") for a in sim["activations"]
                 if a.get("code")]
    for s in (trace.get("steps") or [])[a + 1:b + 1]:
        op = s.get("op") or {}
        if s.get("player") == viewer and op.get("type") == "spsummon" and \
                op.get("code"):
            cards = s.get("cards") or []
            if cards and cards[0].get("location") != 64:
                act_codes.append(op["code"])
    R = RS.restriction_tags(before, after, cards=act_codes)
    # bindings
    bindings = []
    card_reqs = [r for r in reqs if r.get("kind") in ("card",
                                                       "deck_card")]
    generic_reqs = [r for r in reqs if r.get("kind") == "generic_card"]
    for o in O:
        if o.get("kind") != "card":
            continue
        src = o.get("source_zone")
        rel = None
        cand = None
        if src == "deck_search":
            cand = next((r for r in card_reqs if r.get("kind") == "deck_card"
                         and r.get("code") == o["code"]), None)
            rel = "searched_from_deck"
        elif src == "deck_random":
            cand = next((r for r in reqs if r.get("kind") == "deck_count"),
                        None)
            rel = "drawn_from_deck"
        elif src == "deck":
            cand = next((r for r in card_reqs if r.get("zone") == "deck"
                         and r.get("code") == o["code"]), None)
            rel = "from_deck"
        else:
            cand = next((r for r in card_reqs
                         if r.get("code") == o["code"] and
                         r.get("zone") == src), None)
            if src == "hand":
                rel = ("summoned_from_hand" if o["zone"] in ("mzone",
                                                            "szone")
                       else "moved_from_hand")
            elif src == "extra":
                rel = "summoned_from_extra"
            elif src == "grave":
                rel = "revived_from_grave"
            elif src == "removed":
                rel = "returned_from_removed"
            elif src == "overlay":
                rel = "taken_from_overlay"
            elif src in ("mzone", "szone", "field"):
                rel = "moved_from_field"
            elif src == "summoned":
                rel = "created_on_field"
            else:
                rel = "created"
        if cand is None and generic_reqs:
            for g in generic_reqs:
                gz = g.get("zone")
                if gz == (src if src != "summoned" else o.get("zone")) \
                        or (src == "overlay" and gz == "mzone") \
                        or (src == "mzone" and gz == "overlay"):
                    cand = g
                    rel = (rel or "moved") + "_generic"
                    break
        if cand is not None and cand.get("var"):
            bindings.append({
                "from_var": cand.get("var"), "to_var": o.get("var"),
                "code": o.get("code"), "to_zone": o.get("zone"),
                "relation": rel or "bound", "from_zone": src,
            })
    for m in sim["step_moves"]:
        bindings.append({
            "from_var": None, "to_var": None, "relation": "internal_move",
            "code": m["code"], "from_zone": m["from_zone"],
            "to_zone": m["to_zone"], "step": m["step"],
        })
    causal = list(sim["causal_edges"])
    # dedupe causal edges
    seen, uniq_causal = set(), []
    for e in causal:
        k = (e.get("from_step"), e.get("to_step"), e.get("code"),
             e.get("zone"), e.get("kind"))
        if k not in seen:
            seen.add(k)
            uniq_causal.append(e)
    ev_names = sorted({nm for s in
                       (trace.get("steps") or [])[a + 1:b + 1]
                       for nm in (s.get("event_names") or [])})
    A = {
        "steps": [a + 1, b], "n_steps": b - a,
        "boundary_start": a, "boundary_end": b,
        "events": ev_names, "activations": sim["activations"],
        "effect_uses": sim["effect_uses"],
        "causal_edges": uniq_causal, "step_moves": sim["step_moves"],
        "random": bool(sim["deck_random_count"] > 0),
        "normal_summon": bool(sim["normal_summon"]),
        "win_state": any((s.get("win") for s in
                          (trace.get("steps") or [])[a + 1:b + 1])),
    }
    return {
        "P": P, "C": C, "O": O, "R": R, "B": bindings, "A": A,
        "lp": lp,
    }
