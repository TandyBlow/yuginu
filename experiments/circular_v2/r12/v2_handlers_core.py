"""Handler context and group-constraint helpers."""
from . import v2_ast as A
from . import v2_filters as F
from . import v2_groups as G
from . import v2_ops as OPS

_NEG_EVENTS = ("EVENT_SUMMON_NEGATED", "EVENT_SPSUMMON_NEGATED",
               "EVENT_FLIP_SUMMON_NEGATED")
_CHAIN_EVENTS = ("EVENT_CHAIN_NEGATED", "EVENT_CHAIN_DISABLED")
_OPPOSITE = {"self": "opponent", "opponent": "self"}


def make_ctx(doc, lib_funcs, consts, card_id):
    funcs = doc.get("functions") or {}
    aliases = A._getid_aliases(doc, card_id)
    return {
        "card_id": int(card_id), "consts": consts, "aliases": aliases,
        "doc_funcs": funcs, "lib_funcs": lib_funcs,
        "resolve_fn": lambda ref: A.resolve_fn(ref, funcs, lib_funcs,
                                                card_id),
    }


def negated_nodes(body):
    out = set()
    for n in A.walk(body):
        if n.get("node") == "UnOp" and n.get("op") == "not":
            for m in A.walk(n.get("operand")):
                if m.get("node") in ("Call", "Invoke"):
                    out.add(id(m))
    return out


def _rel(expr):
    if not isinstance(expr, dict):
        return None
    if expr.get("node") == "Name":
        return {"tp": "self", "tp2": "self", "1-tp": "opponent"}.get(
            expr.get("id"))
    if expr.get("node") == "BinOp" and expr.get("op") == "-":
        l, r = expr.get("lhs"), expr.get("rhs")
        if isinstance(l, dict) and l.get("node") == "Lit" and \
                l.get("value") == 1 and isinstance(r, dict) and \
                r.get("node") == "Name" and r.get("id") in ("tp", "tp2"):
            return "opponent"
    if expr.get("node") == "Invoke" and \
            expr.get("method") in ("GetHandlerPlayer", "GetOwnerPlayer"):
        return "self"
    return None


def _subject(expr):
    if isinstance(expr, dict) and expr.get("node") == "Name":
        if expr.get("id") in ("rp", "rp2"):
            return "rp"
        if expr.get("id") in ("ep", "ep2"):
            return "ep"
        if expr.get("id") == "dp":
            return "dp"
    return None


def group_constraints(body, ctx, ctx_env=None, neg=None, role="condition"):
    env = ctx_env if ctx_env is not None else G.build_env(body, ctx)
    neg = neg if neg is not None else negated_nodes(body)
    calls = A.iter_calls(body)
    cons = []
    for rec in calls:
        if rec.get("kind") != "duel":
            continue
        name = rec.get("name")
        args = rec.get("args") or ()
        sp = rec.get("span")
        if name in G.GROUP_CALLS:
            for c in G.parse_group_call(name, args, ctx):
                c["span"] = sp
                c["role"] = role
                c["negated"] = id(rec["node"]) in neg
                cons.append(c)
        elif name in ("GetFieldGroupCount", "GetMatchingGroupCount"):
            if name == "GetMatchingGroupCount":
                parsed = G.parse_group_call("GetMatchingGroup", args, ctx)
            else:
                pl = G.player_role(args[0] if args else None, ctx["aliases"])
                s = G.loc_names(args[1] if len(args) > 1 else None, ctx["consts"])
                o = G.loc_names(args[2] if len(args) > 2 else None, ctx["consts"])
                parsed = []
                if pl in ("self", "opponent"):
                    other = _OPPOSITE[pl]
                    if s:
                        parsed.append({"owner": pl, "locations": s,
                                       "filter": F._empty(), "call": name})
                    if o:
                        parsed.append({"owner": other, "locations": o,
                                       "filter": F._empty(), "call": name})
                elif s or o:
                    parsed.append({"owner": "unknown", "locations": s + o,
                                   "filter": F._empty(), "call": name})
            for c in parsed:
                c["span"] = sp
                c["role"] = role
                c["count_check"] = True
                c["negated"] = id(rec["node"]) in neg
                cons.append(c)
        elif name in ("CheckReleaseGroup", "SelectReleaseGroup"):
            pl = G.player_role(args[0] if args else None, ctx["aliases"])
            filt = F.analyze_filter_expr(args[1] if len(args) > 1 else None,
                                         ctx["resolve_fn"], ctx["consts"],
                                         ctx["aliases"])
            cnt = F.resolve_int(args[2], ctx["consts"], ctx["aliases"]) \
                if len(args) > 2 else None
            cons.append({"filter": filt, "owner": pl,
                         "locations": ["LOCATION_MZONE"], "min_count": cnt,
                         "call": name, "span": sp, "role": role,
                         "negated": id(rec["node"]) in neg})
    return cons


def _calls_of(body, name):
    return [r for r in A.iter_calls(body)
            if r.get("kind") == "duel" and r.get("name") == name]
