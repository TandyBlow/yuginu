"""Dispatch normalized supply operations to card or misc handlers."""
from . import effect_util as U
from .effect_supply_card_ops import _emit_card_op
from .effect_supply_misc_ops import _emit_misc_op


def _emit_op(b, o, eff, desc, alt):
    name = o.get("op")
    tgt = o.get("target") or {}
    f = tgt.get("filter") or {}
    raw_owner = tgt.get("owner") or o.get("controller")
    if raw_owner in ("target", "any", "unknown"):
        owner = "any"
    elif raw_owner is None:
        owner = "any" if name in ("special_summon", "destroy", "banish",
                                  "to_deck") else "self"
    else:
        owner = U.norm_owner(raw_owner, "self")
    locs = U.zones_from(tgt.get("locations"))
    fromz = U.zones_from(o.get("from"))
    zones = locs or fromz
    if _emit_card_op(b, o, eff, name, tgt, f, zones, owner, desc, alt):
        return
    if _emit_misc_op(b, o, name, tgt, f, zones, owner, desc, alt):
        return
    if name:
        b.unmodeled.append({"kind": "op:" + str(name),
                            "span": o.get("span")})
