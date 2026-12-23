"""Extract generic requirements/provisions from Lua V2 effect handlers."""
from . import v2_ast as A
from . import v2_filters as F
from . import v2_groups as G
from . import v2_ops as OPS
from .v2_handlers_core import (make_ctx, negated_nodes, _rel,
                               _subject, group_constraints, _calls_of)



def predicates(body, ctx, effect, env=None):
    """Extract condition predicates (phase/turn/actor/reason/zone/chain...)."""
    preds = []
    consts = ctx["consts"]
    phases = sorted({c for c in A.const_names(body)
                     if c.startswith("PHASE_") and c != "PHASE_NONE"})
    if phases:
        preds.append({"pred": "phase", "phases": phases})
    for n in A.walk(body):
        if n.get("node") != "BinOp":
            continue
        op = n.get("op")
        if op not in ("==", "~=", "<", "<=", ">", ">="):
            continue
        l, r = n.get("lhs"), n.get("rhs")
        for a, b in ((l, r), (r, l)):
            subj = _subject(a)
            rel = _rel(b) if subj else None
            if subj and rel:
                if op == "==":
                    relation = rel
                elif op == "~=":
                    relation = _OPPOSITE.get(rel, "any")
                else:
                    relation = f"{op}:{rel}"
                preds.append({"pred": "event_actor", "subject": subj,
                              "relation": relation, "op": op,
                              "span": n.get("span")})
            if isinstance(a, dict) and a.get("node") == "Call" and \
                    A.dotted(a.get("callee")) == "Duel.GetTurnPlayer" and rel:
                preds.append({"pred": "turn_player", "relation": rel,
                              "op": op})
            if isinstance(a, dict) and a.get("node") == "Call" and \
                    A.dotted(a.get("callee")) == "Duel.GetCurrentChain":
                v = F.resolve_int(b, consts, ctx["aliases"])
                if v is not None:
                    preds.append({"pred": "chain_length", "op": op, "value": v})
            if isinstance(a, dict) and a.get("node") == "Call" and \
                    A.dotted(a.get("callee")) == "Duel.GetTurnCount":
                v = F.resolve_int(b, consts, ctx["aliases"])
                if v is not None:
                    preds.append({"pred": "turn_count", "op": op, "value": v})
            if isinstance(a, dict) and a.get("node") == "Call" and \
                    A.dotted(a.get("callee")) in (
                        "Duel.GetLP", "Duel.GetLocationCount",
                        "Duel.GetMZoneCount", "Duel.GetFieldGroupCount",
                        "Duel.GetMatchingGroupCount",
                        "Duel.GetActivityCount"):
                v = F.resolve_int(b, consts, ctx["aliases"])
                if v is not None:
                    preds.append({"pred": "numeric_check",
                                  "call": A.dotted(a.get("callee")),
                                  "op": op, "value": v,
                                  "args": [A.expr_const_text(x)
                                           for x in (a.get("args") or ())]})
        if isinstance(l, dict) and isinstance(r, dict):
            if A.names(l) and "REASON_" in " ".join(A.const_names(r)) and \
                    "r" in A.names(l):
                preds.append({"pred": "reason_flags", "op": op,
                              "flags": sorted(set(
                                  c for c in A.const_names(r)
                                  if c.startswith("REASON_")))})
    for rec in A.iter_calls(body):
        name = rec.get("name")
        args = rec.get("args") or ()
        if rec.get("kind") == "duel":
            if name in ("GetChainInfo",):
                slots = [c for a in args[1:] for c in A.const_names(a)
                         if c.startswith("CHAININFO_")]
                preds.append({"pred": "chain_info", "slots": slots})
            elif name in ("IsChainDisablable", "IsChainNegatable",
                          "IsChainDisabled"):
                preds.append({"pred": "chain_check", "call": name})
            elif name == "IsTurnPlayer":
                preds.append({"pred": "turn_player",
                              "relation": _rel(args[0]) if args else None})
            elif name == "CheckLocation":
                preds.append({"pred": "check_location",
                              "owner": G.player_role(args[0] if args else None,
                                                     ctx["aliases"]),
                              "locations": G.loc_names(
                                  args[1] if len(args) > 1 else None, consts)})
            elif name == "GetLocationCount":
                preds.append({"pred": "location_count",
                              "owner": G.player_role(args[0] if args else None,
                                                     ctx["aliases"]),
                              "locations": G.loc_names(
                                  args[1] if len(args) > 1 else None, consts)})
            elif name == "IsPlayerAffectedByEffect":
                preds.append({"pred": "player_affected",
                              "owner": G.player_role(args[0] if args else None,
                                                     ctx["aliases"]),
                              "effect": A.expr_const_text(
                                  args[1] if len(args) > 1 else {})})
            elif name == "CheckEvent":
                preds.append({"pred": "check_event",
                              "events": [c for c in A.const_names(args)
                                         if c.startswith("EVENT_")]})
            elif name == "IsEnvironment":
                preds.append({"pred": "environment",
                              "codes": [A.expr_const_text(a) for a in args]})
            elif name in ("GetLP",):
                preds.append({"pred": "lp_check", "owner": G.player_role(
                    args[0] if args else None, ctx["aliases"])})
        elif rec.get("kind") == "method":
            obj = A.dotted(rec.get("obj")) if isinstance(rec.get("obj"),
                                                         dict) else None
            if obj == "re" or (isinstance(rec.get("obj"), dict) and
                               rec["obj"].get("node") == "Invoke" and
                               A.dotted(rec["obj"].get("obj")) == "re" and
                               rec["obj"].get("method") == "GetHandler"):
                m = rec.get("name")
                if m == "IsHasType":
                    preds.append({"pred": "reason_types", "values": sorted(
                        c for a in args for c in A.const_names(a))})
                elif m == "IsActiveType":
                    preds.append({"pred": "reason_active_types", "values":
                                  sorted(c for a in args for c in
                                         A.const_names(a))})
                elif m == "IsHasCategory":
                    preds.append({"pred": "reason_categories", "values":
                                  sorted(c for a in args for c in
                                         A.const_names(a))})
                elif m == "IsCode":
                    preds.append({"pred": "reason_codes", "values": [
                        F.resolve_int(a, consts, ctx["aliases"])
                        for a in args]})
                elif m == "IsSetCard":
                    preds.append({"pred": "reason_setcards", "values": [
                        F.resolve_int(a, consts, ctx["aliases"])
                        for a in args]})
    return preds


def analyze_role(role, fn, ctx, effect):
    if not isinstance(fn, dict):
        return {"missing": True}
    body = fn.get("body")
    if role == "condition":
        env = G.build_env(body, ctx)
        cons = group_constraints(body, ctx, env)
        preds = predicates(body, ctx, effect, env)
        return {"constraints": cons, "predicates": preds}
    if role == "cost":
        feas, act = G.split_chk(body)
        env = G.build_env(body, ctx)
        fcons = group_constraints(feas, ctx, env)
        fpreds = predicates(feas, ctx, effect, env)
        calls = A.iter_calls(act)
        costs, choices = OPS.map_costs(calls, env, ctx)
        return {"feasibility_constraints": fcons,
                "feasibility_predicates": fpreds, "costs": costs,
                "choices": choices}
    if role == "target":
        feas, sel = G.split_chk(body)
        env = G.build_env(body, ctx)
        fcons = group_constraints(feas, ctx, env)
        fpreds = predicates(feas, ctx, effect, env)
        scalls = A.iter_calls(sel)
        scons = group_constraints(sel, ctx, env, role="target_select")
        choices = [{"call": r["name"], "player": G.player_role(
            (r.get("args") or [None])[0], ctx["aliases"]), "span": r.get("span")}
            for r in scalls if r.get("kind") == "duel" and
            r.get("name") in ("SelectYesNo", "SelectOption")]
        return {"feasibility_constraints": fcons,
                "feasibility_predicates": fpreds,
                "target_constraints": scons, "choices": choices}
    if role in ("operation", "value"):
        env = G.build_env(body, ctx)
        m = OPS.map_ops(A.iter_calls(body), env, ctx, effect)
        return {"ops": m["ops"], "choices": m["choices"]}
    return {"missing": True}
