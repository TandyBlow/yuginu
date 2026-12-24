"""Public evaluation helpers for V2 AST filters and conditions."""
from . import identity as ID
from .v2_eval_facts import _as_card
from .v2_eval_expr import _run_fn
from .v2_eval_store import _walk


def prepare_candidate(ident, loc_bit=0, controler=None, faceup=True):
    return {"identity": ident, "loc_bit": loc_bit,
            "controler": controler, "faceup": faceup,
            "code": ident.get("code")}


def eval_condition_fn(fn_node, ctx, env_extra=None):
    """Evaluate a condition/target function (e, tp, ...) -> True/False/UNKNOWN."""
    env = dict(env_extra or {})
    e_obj = {"is_effect": True}
    env.setdefault("e", e_obj)
    items = []
    for it in ctx.event_idents:
        if isinstance(it, dict) and it.get("is_card"):
            items.append(it)
        elif isinstance(it, dict) and it.get("identity"):
            items.append(_as_card(it["identity"], env, ctx,
                                  it.get("loc_bit", 0), it.get("controler")))
        else:
            ident = it if isinstance(it, dict) and "code" in it else \
                ID.identity(int(it))
            items.append(_as_card(ident, env, ctx))
    env.setdefault("eg", {"is_eg": True, "items": items})
    env.setdefault("tp", ctx.viewer)
    r = _run_fn(fn_node, env, ctx)
    return r


def eval_filter_node(fn_node, ctx, cand, env_extra=None):
    env = {}
    if not (isinstance(cand, dict) and cand.get("is_card")):
        cand = _as_card(cand, env, ctx)
    env["c"] = cand
    env.update(env_extra or {})
    return _run_fn(fn_node, env, ctx)


def eval_filter_on_ident(fn_node, ctx, ident, loc_bit=0, controler=None,
                         faceup=True, env_extra=None):
    card = _as_card(ident, {}, ctx, loc_bit, controler, faceup)
    env = {"c": card}
    env.update(env_extra or {})
    return _run_fn(fn_node, env, ctx)


def find_fn_returns(fn_node):
    out = []
    for n in _walk(fn_node):
        if n.get("node") == "ReturnStep":
            vals = n.get("values") or []
            if vals:
                out.append(vals[0])
    return out
