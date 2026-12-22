"""Compact resource vectors for coverage comparisons."""


def ca_vector(ca):
    return {
        "self_hand": ca["self_hand"],
        "self_field": ca["self_field"],
        "opp_hand": ca["opp_hand"],
        "opp_field": ca["opp_field"],
        "value": ca["value"],
    }


def vector_of(snap):
    z = snap["zones"]
    p0, p1 = z["0"], z["1"]
    return {
        "self_hand": len(p0.get("hand", ())),
        "self_mzone": len(p0.get("mzone", ())),
        "self_szone": len(p0.get("szone", ())),
        "self_fzone": len(p0.get("fzone", ())),
        "self_grave": len(p0.get("grave", ())),
        "self_removed": len(p0.get("removed", ())),
        "self_extra": len(p0.get("extra", ())),
        "self_overlay": sum(len(c.get("overlays", ())) for c in p0.get("mzone", ())),
        "opp_hand": len(p1.get("hand", ())),
        "opp_mzone": len(p1.get("mzone", ())),
        "opp_szone": len(p1.get("szone", ())),
        "opp_grave": len(p1.get("grave", ())),
        "lp0": snap["lp"][0],
        "lp1": snap["lp"][1],
        "normal_summon_activity": list(snap.get("normal_summon_activity", ())),
    }
