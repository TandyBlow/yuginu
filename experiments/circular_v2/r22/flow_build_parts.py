"""Output and binding construction for tactic resource factors."""
from . import card_meta as CM
from . import resources as RS


def _build_outputs(before, after, sim, viewer, lp):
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
    return O


def _build_bindings(reqs, O, sim):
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
    return bindings
