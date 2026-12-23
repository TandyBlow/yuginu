"""Self-location provider search."""
from . import retrieve_base as B
from . import retrieve_ops as O
from . import retrieve_match as M
from .retrieve_kinds_exists import _CTRL_MATTERS

_SELFLOC_OPS = {
    "MZONE": ("special_summon", "control_change"),
    "SZONE": ("set_szone", "place_field"),
    "FZONE": ("place_field",),
    "HAND": ("search", "to_hand"),
    "GRAVE": ("send_to_grave", "destroy", "discard", "release"),
    "REMOVED": ("banish",),
    "DECK": ("to_deck",),
    "EXTRA": ("to_extra",),
}


def selfloc_options(ret, goal, side, depth_left, owner_card, abs_depth, stack,
                    root_goal):
    if owner_card is None or side != "self":
        return []
    locs = set(M.loc_base(goal.get("locations") or ()))
    if "ONFIELD" in locs:
        locs |= {"MZONE", "SZONE"}
    if not locs:
        return []
    meta = ret.meta(owner_card)
    card = ret.card_json(owner_card) or {}
    out = []
    for loc in sorted(locs):
        for op in _SELFLOC_OPS.get(loc, ()):
            entries = ret.provs("op", op)
            matches = []
            for e in entries:
                prov = e.get("atom") or {}
                dest, ctrl = M.op_destination(prov, "self")
                if loc not in dest:
                    continue
                if loc in _CTRL_MATTERS and ctrl not in ("self", "swap"):
                    continue
                tgt = prov.get("target") or {}
                selfflag = bool(tgt.get("self_card"))
                if selfflag and int(e["card_id"]) != int(owner_card):
                    continue
                filt = tgt.get("filter") or {}
                if not selfflag and filt and \
                        not M.card_matches_filter(meta, filt):
                    continue
                if not selfflag:
                    peff = ret.effect(e["card_id"], e["effect_id"])
                    if not M.meta_matches_effect_targets(peff, meta):
                        continue
                if op == "special_summon" and \
                        M.has_restriction(card, "special_summon_block"):
                    continue
                tier = 0 if selfflag else (1 if filt else 2)
                matches.append((tier, e, selfflag, filt, tgt, prov))
            matches.sort(key=lambda x: (x[0], x[1]["card_id"],
                                        str(x[1]["effect_id"])))
            if len(matches) > ret.max_providers:
                ret.truncated["selfloc_providers"] += \
                    len(matches) - ret.max_providers
            for tier, e, selfflag, filt, tgt, prov in \
                    matches[:ret.max_providers]:
                if not ret.budget_ok():
                    break
                opts = O.make_provider_option(
                    ret, e, "self", goal, depth_left, abs_depth + 1, stack,
                    root_goal)
                approx_target = (not selfflag) and (not filt)
                for o in opts:
                    o.setdefault("metrics", B.empty_metrics())
                    o["metrics"]["notes"].append(
                        "moves_card:%s:%s" % (e["card_id"], op))
                    if approx_target:
                        o["metrics"]["notes"].append(
                            "target_match_approximate")
                    origin = M.loc_base(tgt.get("locations") or ())
                    if loc not in origin and origin:
                        if "HAND" in origin:
                            o["metrics"]["hand_cards"] = sorted(set(
                                o["metrics"]["hand_cards"]) |
                                {int(owner_card)}, key=str)
                        elif "DECK" in origin:
                            o["metrics"]["notes"].append(
                                "card_from_deck:requires draw/search")
                        elif "EXTRA" in origin:
                            o["metrics"]["notes"].append("card_from_extra")
                        elif set(origin) & {"GRAVE", "REMOVED"}:
                            o["metrics"]["notes"].append(
                                "card_from_" + origin[0].lower())
                    out.append(o)
                    if len(out) >= ret.max_options * 4:
                        break
                if len(out) >= ret.max_options * 4:
                    break
            if len(out) >= ret.max_options * 4:
                break
        if len(out) >= ret.max_options * 4:
            break
    return out
