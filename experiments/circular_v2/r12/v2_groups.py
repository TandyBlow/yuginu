"""Group/selection call analysis and handler bindings for V2 handlers."""
from . import v2_ast as A
from . import v2_filters as F
from .v2_group_util import (player_role, loc_names, call_args,
                             is_handler_ref, split_chk, _is_chk_zero)

GROUP_CALLS = {
    "IsExistingMatchingCard": (0, 1, 2, 3, 4),
    "IsExistingTarget": (0, 1, 2, 3, 4),
    "GetMatchingGroup": (0, 1, 2, 3, None),
    "GetMatchingGroupCount": (0, 1, 2, 3, None),
    "GetFirstMatchingCard": (0, 1, 2, 3, None),
    "SelectMatchingCard": (1, 2, 3, 4, 5),
    "SelectTarget": (1, 2, 3, 4, 5),
}


def parse_group_call(name, args, ctx):
    spec = GROUP_CALLS.get(name)
    if not spec:
        return []
    fi, pi, si, oi, ci = spec
    filt = F.analyze_filter_expr(args[fi] if len(args) > fi else None,
                                 ctx["resolve_fn"], ctx["consts"],
                                 ctx["aliases"])
    player = player_role(args[pi] if len(args) > pi else None, ctx["aliases"])
    s_locs = loc_names(args[si] if len(args) > si else None, ctx["consts"])
    o_locs = loc_names(args[oi] if len(args) > oi else None, ctx["consts"])
    min_count = None
    if ci is not None:
        min_count = F.resolve_int(args[ci], ctx["consts"], ctx["aliases"]) \
            if len(args) > ci else None
    out = []
    base = {"filter": filt, "call": name, "player_role": player,
            "s_locs": s_locs, "o_locs": o_locs, "min_count": min_count}
    if player in ("self", "opponent"):
        own = "self" if player == "self" else "opponent"
        other = "opponent" if own == "self" else "self"
        if s_locs:
            out.append({**base, "owner": own, "locations": s_locs})
        if o_locs:
            out.append({**base, "owner": other, "locations": o_locs})
    else:
        if s_locs or o_locs:
            out.append({**base, "owner": "unknown",
                        "locations": sorted(set(s_locs + o_locs))})
    return out


def _desc_for_call(rec, ctx):
    name = rec.get("name")
    args = rec.get("args") or ()
    if name in GROUP_CALLS:
        cs = parse_group_call(name, args, ctx)
        return {"kind": "group", "constraints": cs, "call": name}
    if name == "GetFieldGroup":
        p = player_role(args[0] if args else None)
        role = "self" if p == "self" else "opponent" if p == "opponent" else "unknown"
        return {"kind": "group", "constraints": [{
            "filter": F._empty() if hasattr(F, "_empty") else {},
            "owner": role, "locations": loc_names(args[1], ctx["consts"]) +
            loc_names(args[2], ctx["consts"]), "call": name}], "call": name}
    if name == "GetChainInfo":
        slots = [c for a in args[1:] for c in A.const_names(a)
                 if c.startswith("CHAININFO_")]
        return {"kind": "chain_info", "slots": slots}
    if name in ("GetFirstTarget", "GetTarget"):
        return {"kind": "target", "constraints": []}
    if name == "GetOperatedGroup":
        return {"kind": "group", "constraints": [], "source": "eg"}
    if name in ("GetDecktopGroup",):
        return {"kind": "group", "constraints": [{
            "filter": {}, "owner": "self", "locations": ["LOCATION_DECK"],
            "call": name}], "call": name}
    return None


def build_env(body, ctx):
    """Light-weight binding table for locals inside one handler."""
    env = {}

    def visit(node):
        if isinstance(node, list):
            for x in node:
                visit(x)
            return
        if not isinstance(node, dict):
            return
        k = node.get("node")
        if k in ("LocalAssign", "Assign"):
            tg = node.get("targets") or []
            vs = node.get("values") or []
            if len(tg) == 1 and tg[0].get("node") == "Name":
                var = tg[0].get("id")
                val = vs[0] if len(vs) == 1 else None
                if val is not None:
                    if val.get("node") == "Name":
                        if val.get("id") in env:
                            env[var] = env[val["id"]]
                    elif val.get("node") == "Call":
                        callee = A.dotted(val.get("callee"))
                        if callee == "Duel.GetChainInfo":
                            slots = [c for a in (val.get("args") or ())[1:]
                                     for c in A.const_names(a)
                                     if c.startswith("CHAININFO_")]
                            env[var] = {"kind": "chain_info", "slots": slots}
                        else:
                            rec = {"kind": "duel", "name": (callee or "")[5:]
                                   if callee else "?", "args": val.get("args") or (),
                                   "node": val}
                            d = _desc_for_call(rec, ctx)
                            if d:
                                env[var] = d
                    elif val.get("node") == "Invoke":
                        if val.get("method") == "GetHandler":
                            env[var] = {"kind": "card", "role": "handler"}
            elif len(tg) > 1 and len(vs) == 1 and \
                    isinstance(vs[0], dict) and vs[0].get("node") == "Call":
                callee = A.dotted(vs[0].get("callee"))
                if callee == "Duel.GetChainInfo":
                    slots = [c for a in (vs[0].get("args") or ())[1:]
                             for c in A.const_names(a)
                             if c.startswith("CHAININFO_")]
                    for i, t in enumerate(tg):
                        if t.get("node") == "Name" and i < len(slots):
                            env[t["id"]] = {"kind": "chain_info",
                                            "slots": [slots[i]]}
        for k2, v in node.items():
            if k2 not in ("node", "span") and isinstance(v, (dict, list)):
                visit(v)

    visit(body)
    return env


def resolve_group(expr, env, ctx):
    """Resolve an expression to group constraints or a handler marker."""
    if not isinstance(expr, dict):
        return []
    if is_handler_ref(expr, env):
        return [{"filter": {}, "owner": "self", "locations": [],
                 "self_card": True, "call": "handler"}]
    if expr.get("node") == "Name" and expr.get("id") in env:
        d = env[expr["id"]]
        if d.get("kind") == "group":
            return d.get("constraints") or []
        if d.get("kind") == "target":
            return [{"filter": {}, "owner": "target", "locations": [],
                     "call": "target"}]
    if expr.get("node") == "Call":
        callee = A.dotted(expr.get("callee"))
        if callee and callee.startswith("Duel."):
            rec = {"kind": "duel", "name": callee[5:],
                   "args": expr.get("args") or (), "node": expr}
            if callee[5:] in ("GetFirstTarget", "GetTarget"):
                return [{"filter": {}, "owner": "target", "locations": [],
                         "call": "target"}]
            if callee[5:] in GROUP_CALLS or callee[5:] == "GetFieldGroup":
                return [dict(c, call=c.get("call") or callee[5:])
                        for c in parse_group_call(callee[5:],
                                                  expr.get("args") or (), ctx)]
        if callee == "Group.FromCards":
            return [{"filter": {}, "owner": "self", "locations": [],
                     "self_card": True, "call": "Group.FromCards"}]
    if expr.get("node") == "Invoke" and expr.get("method") == "Clone" and \
            isinstance(expr.get("obj"), dict):
        return resolve_group(expr.get("obj"), env, ctx)
    return []
