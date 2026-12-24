"""Tactic signature canonicalization for dedup/merge."""
from .paths import sha_obj


def _op_sig(op):
    role = op.get("role") or {}
    return {
        "prompt": op.get("prompt"), "type": op.get("type"),
        "code": op.get("code"), "desc": op.get("desc"),
        "codes": sorted(op.get("codes") or []),
        "value": op.get("value"), "loc": op.get("loc"),
        "role": {k: role.get(k) for k in
                 ("location", "zone", "patterns", "count", "at_least",
                  "material_rule")} if role else None,
    }


def _req_sig(r):
    k = r.get("kind")
    if k == "card":
        return (k, r.get("code"), r.get("zone"), r.get("count"),
                bool(r.get("consume")))
    if k == "generic_card":
        return (k, r.get("zone"), tuple(r.get("patterns") or []),
                r.get("count"), bool(r.get("consume")),
                (r.get("material_rule") or {}).get("kind"))
    if k in ("deck_card",):
        return (k, r.get("code"), r.get("count"), bool(r.get("consume")))
    if k in ("deck_count", "normal_summon"):
        return (k, r.get("count"), bool(r.get("consume")))
    if k == "lp":
        return (k, r.get("amount"))
    if k == "effect_use":
        return (k, r.get("key"))
    return (k, str(r.get("value")))


def _out_sig(o):
    k = o.get("kind")
    if k == "card":
        return (k, o.get("code"), o.get("zone"), o.get("count"),
                o.get("source_zone"))
    if k == "card_state":
        return (k, o.get("code"), o.get("zone"), tuple(o.get("after") or []))
    if k == "damage":
        return (k, o.get("amount"))
    if k == "lp_gain":
        return (k, o.get("amount"))
    return (k, str(o.get("opponent_lp")))


def _restr_sig(r):
    return tuple(sorted((k, str(r.get(k))) for k in
                        ("kind", "value", "engine_code", "source", "scope")
                        if r.get(k) is not None))


def tactic_signature(ops, factors):
    A = factors["A"]
    return sha_obj({
        "ops": [_op_sig(o) for o in ops],
        "P": sorted(_req_sig(r) for r in factors["P"]),
        "C": sorted(_req_sig(r) for r in factors["C"]),
        "O": sorted(_out_sig(o) for o in factors["O"]),
        "R": sorted(_restr_sig(r) for r in factors["R"]),
        "effect_uses": sorted(set(a.get("hopt_key") or
                                  f"{a.get('code')}:{a.get('desc')}"
                                  for a in A.get("activations") or []
                                  if a.get("type") in ("activate",
                                                       "chain"))),
    })
