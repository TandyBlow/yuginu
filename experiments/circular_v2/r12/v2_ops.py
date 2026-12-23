"""Map Duel.* calls in V2 handler bodies to generic effect operations."""
import re

from . import v2_ast as A
from . import v2_filters as F
from . import v2_groups as G
from .v2_ops_util import (_OP_EVENTS, _GROUP_ARG, _reason_flags,
                           _player_role, _negate_modes, _neg_event)
from .v2_ops_costs import map_costs

def map_ops(calls, env, ctx, effect):
    """Map a handler's calls to provision/choice/cost records."""
    out, costs, choices, unresolved = [], [], [], []
    for rec in calls:
        if rec.get("kind") != "duel":
            if rec.get("kind") == "method" and rec.get("name") == "RegisterEffect":
                obj = rec.get("obj")
                tgt = "self" if G.is_handler_ref(obj, env) else (
                    "grant" if obj is not None else "unknown")
                out.append({"op": "grant_effect", "target": tgt,
                            "span": rec.get("span"), "rule": "invoke:RegisterEffect"})
            continue
        name = rec.get("name")
        args = rec.get("args") or ()
        sp = rec.get("span")
        if name in _OP_EVENTS:
            op, events = _OP_EVENTS[name]
            gi = _GROUP_ARG.get(name)
            cons = G.resolve_group(args[gi], env, ctx) if gi is not None and \
                len(args) > gi else []
            if not cons:
                cons = [{"filter": {}, "owner": "unknown", "locations": [],
                         "call": name}]
            if name == "SendtoHand":
                pl = _player_role(args[1] if len(args) > 1 else None,
                                  ctx["aliases"])
                for c in cons:
                    c["controller"] = "opponent" if pl == "opponent" else (
                        "self" if pl in ("self", "owner") else pl)
                    f = c.get("filter") or {}
                    if not c.get("self_card") and \
                            "LOCATION_DECK" in (c.get("locations") or ()):
                        out.append({"op": "search", "target": c, "span": sp,
                                    "from": "LOCATION_DECK"})
            if name == "SendtoDeck":
                for c in cons:
                    if "LOCATION_EXTRA" in (c.get("locations") or ()) or \
                            (c.get("filter", {}).get("type_groups") and
                             any("FUSION" in g.get("names", []) or
                                 "SYNCHRO" in g.get("names", []) or
                                 "XYZ" in g.get("names", []) or
                                 "LINK" in g.get("names", [])
                                 for g in c["filter"]["type_groups"])):
                        c["to_extra"] = True
            if name == "SSet":
                pl = _player_role(args[0] if args else None, ctx["aliases"])
                for c in cons:
                    c["controller"] = pl
            if name == "MoveToField":
                loc = G.loc_names(args[3] if len(args) > 3 else None,
                                  ctx["consts"])
                pl = _player_role(args[2] if len(args) > 2 else None,
                                  ctx["aliases"])
                for c in cons:
                    c["locations"] = loc or c.get("locations") or []
                    c["controller"] = pl
            if name == "DiscardHand":
                pl = _player_role(args[0] if args else None, ctx["aliases"])
                cons = [{"filter": F.analyze_filter_expr(
                    args[1] if len(args) > 1 else None, ctx["resolve_fn"],
                    ctx["consts"], ctx["aliases"]), "owner": pl,
                    "locations": ["LOCATION_HAND"], "call": name}]
            if name in ("Draw", "Damage", "Recover", "Release", "Overlay"):
                pl = _player_role(args[0] if args else None, ctx["aliases"])
                for c in cons:
                    if c.get("owner") == "unknown" or name == "Release":
                        c["owner"] = pl if pl != "unknown" else c.get("owner")
            for c in cons:
                out.append({"op": op, "target": c, "span": sp,
                            "events": list(events), "call": name})
            continue
        if name in ("SpecialSummon", "SpecialSummonStep", "SpecialSummonComplete"):
            cons = G.resolve_group(args[0], env, ctx) if args else []
            if not cons:
                cons = [{"filter": {}, "owner": "unknown", "locations": [],
                         "call": name}]
            sum_actor = _player_role(args[2] if len(args) > 2 else None,
                                     ctx["aliases"])
            ctrl = _player_role(args[3] if len(args) > 3 else None,
                                ctx["aliases"])
            if ctrl == "unknown":
                ctrl = sum_actor
            for c in cons:
                out.append({"op": "special_summon", "target": c, "span": sp,
                            "controller": ctrl, "actor": sum_actor,
                            "events": ["EVENT_SPSUMMON",
                                       "EVENT_SPSUMMON_SUCCESS"],
                            "call": name})
            continue
        if name == "Summon":
            pl = _player_role(args[0] if args else None, ctx["aliases"])
            cons = G.resolve_group(args[1] if len(args) > 1 else None, env, ctx)
            out.append({"op": "normal_summon", "target": cons or [{}],
                        "controller": pl, "extra": True, "span": sp,
                        "events": ["EVENT_SUMMON", "EVENT_SUMMON_SUCCESS"],
                        "call": name})
            continue
        if name in ("GetControl", "SwapControl"):
            if name == "GetControl":
                cons = G.resolve_group(args[0] if args else None, env, ctx)
                pl = _player_role(args[1] if len(args) > 1 else None,
                                  ctx["aliases"])
            else:
                cons = []
                for a in args[:2]:
                    cons.extend(G.resolve_group(a, env, ctx))
                pl = "swap"
            out.append({"op": "control_change" if name == "GetControl"
                        else "control_swap", "target": cons or [{}],
                        "controller": pl, "span": sp,
                        "events": ["EVENT_CONTROL_CHANGED"], "call": name})
            continue
        if name == "NegateSummon":
            for mode in _negate_modes(effect):
                ev = _neg_event(mode)
                out.append({"op": "negate_summon", "mode": mode,
                            "span": sp, "events": [ev], "call": name})
            continue
        if name in ("NegateActivation", "NegateEffect", "NegateRelatedChain"):
            op = {"NegateActivation": "negate_activation",
                  "NegateEffect": "negate_effect",
                  "NegateRelatedChain": "negate_related_chain"}[name]
            evs = {"negate_activation": ["EVENT_CHAIN_NEGATED"],
                   "negate_effect": ["EVENT_CHAIN_DISABLED"],
                   "negate_related_chain": []}[op]
            out.append({"op": op, "span": sp, "events": evs, "call": name})
            continue
        if name == "NegateAttack":
            out.append({"op": "negate_attack", "span": sp,
                        "events": ["EVENT_ATTACK_DISABLED"], "call": name})
            continue
        if name in ("RaiseEvent", "RaiseSingleEvent"):
            from .v2_effects import _sym as _effect_sym
            code = _effect_sym(args[1] if len(args) > 1 else {}, ctx["aliases"])
            if not isinstance(code, str):
                code = A.expr_const_text(args[1] if len(args) > 1 else {})
            actor_expr = args[4] if len(args) > 4 else None
            actor_role = G.player_role(actor_expr, ctx["aliases"])
            actor_var = A.dotted(actor_expr) if isinstance(actor_expr, dict) else None
            actor_slot = None
            if actor_var and actor_var in env:
                d = env[actor_var]
                if d.get("kind") == "chain_info" and d.get("slots"):
                    actor_slot = d["slots"][0]
            out.append({"op": "raise_event", "event": code,
                        "actor": actor_role, "actor_var": actor_var,
                        "actor_slot": actor_slot, "span": sp, "call": name})
            continue
        if name == "RegisterEffect":
            pl = _player_role(args[1] if len(args) > 1 else None,
                              ctx["aliases"])
            out.append({"op": "grant_effect", "target": pl, "span": sp,
                        "call": name})
            continue
        if name in ("SelectYesNo", "SelectOption", "SelectEffectYesNo"):
            pl = _player_role(args[0] if args else None, ctx["aliases"])
            choices.append({"call": name, "player": pl, "span": sp})
            continue
        if name in ("SendtoGrave",):
            continue
    # cost ops in cost handler are handled by caller via same mapper
    return {"ops": out, "choices": choices, "unresolved": unresolved}
