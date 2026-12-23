"""Group helper functions."""
from . import v2_ast as A
from . import v2_filters as F


def player_role(expr, aliases=None):
    if not isinstance(expr, dict):
        return "unknown"
    k = expr.get("node")
    if k == "Name":
        i = expr.get("id")
        if i in ("tp", "tp2"):
            return "self"
        if i in ("rp", "ep", "ep2"):
            return "event_player"
        if i == "dp":
            return "disabler"
        return "unknown"
    if k == "Lit" and expr.get("value") in (0, 1):
        return "player%d" % expr["value"]
    if k == "Invoke" and expr.get("method") in (
            "GetHandlerPlayer", "GetOwnerPlayer", "GetControler"):
        if A.dotted(expr.get("obj")) == "e":
            return "self"
    if k == "BinOp" and expr.get("op") == "-":
        l, r = expr.get("lhs"), expr.get("rhs")
        if isinstance(l, dict) and l.get("node") == "Lit" and \
                l.get("value") == 1 and isinstance(r, dict) and \
                r.get("node") == "Name" and r.get("id") in ("tp", "tp2"):
            return "opponent"
    if k == "Call" and A.dotted(expr.get("callee")) in (
            "Duel.GetTurnPlayer",):
        return "turn_player"
    return "unknown"


def loc_names(expr, consts):
    out = []
    if not isinstance(expr, dict):
        return out
    for c in A.const_names(expr):
        if c.startswith("LOCATION_"):
            out.append(c)
    if not out:
        v = F.resolve_int(expr, consts)
        if isinstance(v, int) and v > 0:
            for name, bit in consts.items():
                if name.startswith("LOCATION_") and bit == v and \
                        name not in ("LOCATION_ONFIELD", "LOCATION_OVERLAY"):
                    out.append(name)
    return sorted(set(out))


def call_args(rec):
    return rec.get("args") or ()


def is_handler_ref(expr, env):
    if not isinstance(expr, dict):
        return False
    d = A.dotted(expr)
    if d in ("c", "e:GetHandler()"):
        return True
    if expr.get("node") == "Invoke" and expr.get("method") == "GetHandler" and \
            A.dotted(expr.get("obj")) == "e":
        return True
    if expr.get("node") == "Name" and env.get(expr.get("id"), {}).get(
            "kind") == "card" and env[expr["id"]].get("role") == "handler":
        return True
    return False


def split_chk(body):
    """Split a handler body into (chk0 feasibility block, action block)."""
    feas, rest = [], []

    def walk_steps(node, out):
        if isinstance(node, dict) and node.get("node") == "Block":
            for st in node.get("body") or ():
                visit(st, out)
        elif isinstance(node, dict):
            visit(node, out)

    def visit(st, out):
        if not isinstance(st, dict):
            return
        if st.get("node") == "IfStep":
            for br in st.get("branches") or ():
                cond = br.get("cond")
                if _is_chk_zero(cond):
                    walk_steps(br.get("body"), feas)
                    continue
                out.append({"node": "IfStep", "branches": [{
                    "node": "Branch", "cond": cond,
                    "body": br.get("body")}],
                    "orelse": st.get("orelse") if br is
                    (st.get("branches") or [None])[-1] else None})
                walk_steps(br.get("body"), out)
            if st.get("orelse") and not all(
                    _is_chk_zero(b.get("cond"))
                    for b in st.get("branches") or ()):
                walk_steps(st.get("orelse"), out)
            return
        out.append(st)
        for key in ("body", "orelse"):
            if isinstance(st.get(key), dict):
                walk_steps(st.get(key), out)

    walk_steps(body, rest)
    return {"node": "Block", "body": feas}, {"node": "Block", "body": rest}


def _is_chk_zero(cond):
    if not isinstance(cond, dict) or cond.get("node") != "BinOp":
        return False
    if cond.get("op") != "==":
        return False
    l, r = cond.get("lhs"), cond.get("rhs")
    return (isinstance(l, dict) and l.get("node") == "Name" and
            l.get("id") == "chk" and isinstance(r, dict) and
            r.get("node") == "Lit" and r.get("value") == 0) or \
        (isinstance(r, dict) and r.get("node") == "Name" and
         r.get("id") == "chk" and isinstance(l, dict) and
         l.get("node") == "Lit" and l.get("value") == 0)
