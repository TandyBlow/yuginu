"""Core expression evaluator and function runner for V2 AST."""
from . import identity as ID
from .v2_eval_facts import _as_card, _binop
from .v2_eval_methods import _card_method, _eg_method
from .v2_eval_duel import _duel_call
from .v2_eval_store import (_UNKNOWN, _num, _truth, resolve_fn)


def eval_filter_fn(expr, ctx, cand, extra_env=None):
    fn = resolve_fn(ctx.doc, expr, ctx.cid)
    if fn is None:
        return _UNKNOWN
    env = {"c": cand, "tp": ctx.viewer, "handler": ctx.handler}
    env.update(extra_env or {})
    return _run_fn(fn, env, ctx)


def _run_fn(fn, env, ctx):
    body = fn.get("body") if fn.get("node") == "FunctionDef" else fn
    if isinstance(body, dict) and body.get("node") == "Block":
        r = _run_block(body.get("body") or [], env, ctx)
        return r
    return _UNKNOWN


def _run_block(stmts, env, ctx):
    for st in stmts or ():
        n = st.get("node")
        if n == "ReturnStep":
            vals = st.get("values") or []
            return _eval(vals[0], env, ctx) if vals else None
        if n == "LocalAssign" or n == "Assign":
            vals = st.get("values") or []
            if len(vals) == 1 and len(st.get("targets") or []) == 1:
                tgt = st["targets"][0]
                if tgt.get("node") == "Name":
                    env[tgt["id"]] = _eval(vals[0], env, ctx)
            continue
        if n == "IfStep":
            for br in st.get("branches") or []:
                cond = _truth(_eval(br.get("cond"), env, ctx))
                if cond is True:
                    r = _run_block((br.get("body") or {}).get("body") or [],
                                   env, ctx)
                    if r is not _UNKNOWN and r is not None:
                        return r
                    break
                if cond is _UNKNOWN:
                    return _UNKNOWN
            else:
                if st.get("orelse"):
                    r = _run_block((st["orelse"] or {}).get("body") or [],
                                   env, ctx)
                    if r is not _UNKNOWN and r is not None:
                        return r
            continue
        if n == "CallStep":
            _eval(st.get("expr"), env, ctx)
            continue
    return _UNKNOWN


def _eval(node, env, ctx):
    if node is None:
        return None
    if not isinstance(node, dict):
        return node
    n = node.get("node")
    if n == "Lit":
        return node.get("value")
    if n == "ConstRef":
        return ctx.const(node.get("name"))
    if n == "Paren":
        return _eval(node.get("expr"), env, ctx)
    if n == "Name":
        nm = node.get("id")
        if nm in env:
            v = env[nm]
            if isinstance(v, dict) and v.get("identity"):
                return _as_card(v["identity"], env, ctx, v.get("loc_bit", 0),
                                v.get("controler"), v.get("faceup", True))
            return v
        if nm == "handler":
            return ctx.handler
        if nm == "tp":
            return ctx.viewer
        return node.get("id")
    if n == "Field":
        obj = _eval(node.get("obj"), env, ctx)
        nm = node.get("name")
        if isinstance(obj, dict) and obj.get("is_card"):
            return _card_method(obj, nm, [], env, ctx, node)
        if isinstance(obj, dict) and obj.get("is_eg"):
            return _eg_method(obj, nm, [], env, ctx, node)
        fns = ctx.doc.get("functions") or {}
        if isinstance(node.get("obj"), dict) and \
                node["obj"].get("node") == "Name":
            base = node["obj"].get("id")
            cand = fns.get(f"{base}.{nm}") or fns.get(f"c{ctx.cid}.{nm}")
            if cand is not None:
                return {"fn_ref": cand}
        return _UNKNOWN
    if n == "UnOp":
        v = _eval(node.get("operand"), env, ctx)
        if node.get("op") == "not":
            return _UNKNOWN if v is _UNKNOWN else (not bool(v))
        if node.get("op") == "-":
            return -v if _num(v) else _UNKNOWN
        if node.get("op") == "#":
            return len(v) if isinstance(v, (list, tuple)) else _UNKNOWN
        return _UNKNOWN
    if n == "BinOp":
        a = _eval(node.get("lhs"), env, ctx)
        b = _eval(node.get("rhs"), env, ctx)
        return _binop(node.get("op"), a, b)
    if n == "Call":
        callee = node.get("callee") or {}
        args = node.get("args") or []
        if callee.get("node") == "Field":
            obj = callee.get("obj") or {}
            if obj.get("node") == "Name" and obj.get("id") == "Duel":
                return _duel_call(callee.get("name"), args, env, ctx)
        if callee.get("node") == "Invoke":
            return _invoke(callee, args, env, ctx)
        ref = _eval(callee, env, ctx)
        if isinstance(ref, dict) and "fn_ref" in ref:
            return _run_fn(ref["fn_ref"], dict(env), ctx)
        return _UNKNOWN
    if n == "Invoke":
        return _invoke(node, [], env, ctx)
    if n == "FuncLit":
        return {"fn_ref": node}
    if n == "Field":
        return _UNKNOWN
    return _UNKNOWN


def _invoke(node, extra_args, env, ctx):
    obj_node = node.get("obj")
    method = node.get("method")
    args = list(node.get("args") or []) + list(extra_args)
    obj_raw = _eval(obj_node, env, ctx)
    if isinstance(obj_raw, dict) and obj_raw.get("is_card"):
        return _card_method(obj_raw, method, args, env, ctx, node)
    if isinstance(obj_raw, dict) and obj_raw.get("is_eg"):
        return _eg_method(obj_raw, method, args, env, ctx, node)
    if isinstance(obj_raw, dict) and obj_raw.get("fn_ref") is not None:
        if method in ("GetHandler",):
            return ctx.handler
        if method == "IsDisabled":
            return False
        return _UNKNOWN
    # obj may be a name like e, eg, tp, Duel
    if isinstance(obj_node, dict) and obj_node.get("node") == "Name":
        nm = obj_node.get("id")
        if nm == "Duel":
            return _duel_call(method, args, env, ctx)
        if nm in env:
            v = env[nm]
            if isinstance(v, dict) and v.get("is_card"):
                return _card_method(v, method, args, env, ctx, node)
            if isinstance(v, dict) and v.get("is_eg"):
                return _eg_method(v, method, args, env, ctx, node)
        if nm == "eg":
            v = env.get("eg")
            if isinstance(v, dict) and v.get("is_eg"):
                return _eg_method(v, method, args, env, ctx, node)
        if nm == "c":
            v = env.get("c")
            if isinstance(v, dict) and v.get("is_card"):
                return _card_method(v, method, args, env, ctx, node)
        if nm == "e":
            if method == "GetHandler":
                return ctx.handler
            if method == "GetLabelObject":
                return {"fn_ref": None}
            return _UNKNOWN
        if nm == "eg" or method in ("IsExists", "IsContains", "GetFirst"):
            return _UNKNOWN
    return _UNKNOWN
