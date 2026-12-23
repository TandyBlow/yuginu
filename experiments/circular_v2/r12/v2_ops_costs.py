"""Cost-handler mapping to cost records."""
from . import v2_filters as F
from . import v2_groups as G
from .v2_ops_util import _reason_flags, _player_role


def map_costs(calls, env, ctx):
    """Map cost-handler calls to cost records."""
    costs, choices = [], []
    for rec in calls:
        if rec.get("kind") != "duel":
            continue
        name = rec.get("name")
        args = rec.get("args") or ()
        sp = rec.get("span")
        flags = _reason_flags(args)
        if name in ("SelectYesNo", "SelectOption", "SelectEffectYesNo"):
            choices.append({"call": name, "player": _player_role(
                args[0] if args else None, ctx["aliases"]), "span": sp})
            continue
        if name == "SendtoGrave":
            cons = G.resolve_group(args[0] if args else None, env, ctx)
            selfc = any(c.get("self_card") for c in cons)
            costs.append({"cost": "send_self_to_grave" if selfc else
                          "send_to_grave", "discard": "REASON_DISCARD" in flags,
                          "target": cons if not selfc else [], "span": sp})
        elif name == "Remove":
            cons = G.resolve_group(args[0] if args else None, env, ctx)
            selfc = any(c.get("self_card") for c in cons)
            costs.append({"cost": "banish_self" if selfc else "banish",
                          "target": cons if not selfc else [], "span": sp})
        elif name == "Release":
            cons = G.resolve_group(args[0] if args else None, env, ctx)
            costs.append({"cost": "release", "target": cons, "span": sp})
        elif name == "DiscardHand":
            pl = _player_role(args[0] if args else None, ctx["aliases"])
            filt = F.analyze_filter_expr(args[1] if len(args) > 1 else None,
                                         ctx["resolve_fn"], ctx["consts"],
                                         ctx["aliases"])
            costs.append({"cost": "discard", "target": [{
                "owner": pl, "locations": ["LOCATION_HAND"], "filter": filt}],
                "span": sp})
        elif name == "Detach":
            costs.append({"cost": "detach", "span": sp})
        elif name in ("PayLPCost",):
            costs.append({"cost": "pay_lp", "span": sp})
        elif name == "SendtoDeck":
            cons = G.resolve_group(args[0] if args else None, env, ctx)
            costs.append({"cost": "return_to_deck", "target": cons, "span": sp})
        elif name == "ChangePosition":
            costs.append({"cost": "change_position", "span": sp})
        elif name in ("CheckLPCost", "SelectReleaseGroup", "CheckReleaseGroup"):
            continue
        elif name in ("Hint", "BreakEffect", "ConfirmCards", "GetFirstTarget",
                      "SelectMatchingCard", "SelectTarget", "IsExistingMatchingCard",
                      "GetMatchingGroup", "IsExistingTarget", "GetChainInfo"):
            continue
    return costs, choices
