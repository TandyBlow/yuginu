"""Minimal evaluator for V2 AST condition/filter/target functions."""
import json
import sqlite3
import threading

from . import paths, identity as ID

_LOCK = threading.Lock()
_CACHE = {}
_UNKNOWN = object()


def _consts(v2):
    k = "consts"
    if k in _CACHE:
        return _CACHE[k]
    out = {}
    row = v2_script(v2, "script/constant.lua")
    if row:
        doc = json.loads(row)
        for n in _walk(doc.get("top_body")):
            if n.get("node") == "Assign":
                tgs, vls = n.get("targets") or [], n.get("values") or []
                if len(tgs) == 1 and len(vls) == 1 and \
                        tgs[0].get("node") == "Name" and \
                        vls[0].get("node") == "Lit" and \
                        isinstance(vls[0].get("value"), int):
                    out[tgs[0]["id"]] = vls[0]["value"]
    _CACHE[k] = out
    return out


def _conn():
    if "conn" not in _CACHE:
        _CACHE["conn"] = sqlite3.connect(f"file:{paths.V2_SCRIPT_DB}?mode=ro",
                                         uri=True)
    return _CACHE["conn"]


def v2_script(conn, path):
    row = conn.execute("select json from v2_script where path=?",
                       (path,)).fetchone()
    return row[0] if row else None


def raw_doc(cid):
    key = ("doc", int(cid))
    if key not in _CACHE:
        txt = v2_script(_conn(), f"script/c{int(cid)}.lua")
        _CACHE[key] = json.loads(txt) if txt else None
    return _CACHE[key]


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def resolve_fn(doc, expr, cid):
    if not isinstance(expr, dict):
        return None
    n = expr.get("node")
    if n == "Field":
        obj, name = expr.get("obj"), expr.get("name")
        if isinstance(obj, dict) and obj.get("node") == "Name":
            base = obj.get("id")
            fns = doc.get("functions") or {}
            return fns.get(f"{base}.{name}") or fns.get(f"c{cid}.{name}") \
                or fns.get(name)
    if n == "Name":
        fns = doc.get("functions") or {}
        nm = expr.get("id")
        return fns.get(nm) or fns.get(f"c{cid}.{nm}")
    if n == "FuncLit":
        return expr
    return None


class Ctx:
    def __init__(self, cid, state=None, event_idents=None, viewer=0,
                 handler=None, candidate=None, cand_zone=None):
        self.cid = int(cid)
        self.doc = raw_doc(cid) or {}
        self.consts = _consts(_conn())
        self.state = state or {}
        self.event_idents = list(event_idents or [])
        self.viewer = int(viewer)
        self.handler = int(handler if handler is not None else cid)
        self.candidate = candidate
        self.cand_zone = cand_zone

    def const(self, name):
        return self.consts.get(name)


def _num(v):
    return type(v) is int or type(v) is float


def _truth(v):
    if v is _UNKNOWN:
        return _UNKNOWN
    if v is None:
        return False
    return bool(v)


def _binop(op, a, b):
    if a is _UNKNOWN or b is _UNKNOWN:
        if op == "and":
            if a is False or b is False:
                return False
            return _UNKNOWN
        if op == "or":
            if a is True or b is True:
                return True
            return _UNKNOWN
        return _UNKNOWN
    if op == "and":
        return bool(a) and bool(b)
    if op == "or":
        return bool(a) or bool(b)
    if op == "==":
        return a == b
    if op == "~=":
        return a != b
    if op == "<":
        return _num(a) and _num(b) and a < b
    if op == "<=":
        return _num(a) and _num(b) and a <= b
    if op == ">":
        return _num(a) and _num(b) and a > b
    if op == ">=":
        return _num(a) and _num(b) and a >= b
    if op == "+":
        return a + b if _num(a) and _num(b) else _UNKNOWN
    if op == "-":
        return a - b if _num(a) and _num(b) else _UNKNOWN
    if op == "*":
        return a * b if _num(a) and _num(b) else _UNKNOWN
    if op == "|":
        return a | b if _num(a) and _num(b) else _UNKNOWN
    if op == "&":
        return a & b if _num(a) and _num(b) else _UNKNOWN
    return _UNKNOWN


def _state_cards(items):
    """Normalize state field entries into identity objects."""
    out = []
    for x in items or ():
        if isinstance(x, dict) and x.get("identity"):
            out.append(x["identity"])
        elif isinstance(x, dict) and "code" in x:
            out.append(ID.identity(x["code"]))
        elif isinstance(x, int):
            out.append(ID.identity(x))
    return out


def _candidate_by_zone(ctx, owner, locs):
    st = ctx.state or {}
    side = "self" if owner == ctx.viewer else "opp"
    locs = set(locs or ())
    out = []
    if "LOCATION_MZONE" in locs or "LOCATION_ONFIELD" in locs:
        out += _state_cards((st.get("field") or {}).get(side, []))
    if "LOCATION_HAND" in locs:
        for c in (st.get("hand") or {}).get(side, []):
            out.append(ID.identity(c))
    if "LOCATION_GRAVE" in locs:
        for c in (st.get("grave") or {}).get(side, []):
            out.append(ID.identity(c))
    if "LOCATION_DECK" in locs:
        for c in (st.get("deck") or {}).get(side, []):
            out.append(ID.identity(c))
    if "LOCATION_EXTRA" in locs:
        for c in (st.get("extra") or {}).get(side, []):
            out.append(ID.identity(c))
    if "LOCATION_REMOVED" in locs:
        for c in (st.get("removed") or {}).get(side, []):
            out.append(ID.identity(c))
    return out


def _loc_bit(name):
    return {"LOCATION_HAND": 0x02, "LOCATION_MZONE": 0x04,
            "LOCATION_SZONE": 0x08, "LOCATION_GRAVE": 0x10,
            "LOCATION_REMOVED": 0x20, "LOCATION_DECK": 0x01,
            "LOCATION_EXTRA": 0x40, "LOCATION_ONFIELD": 0x0C,
            "LOCATION_FZONE": 0x100, "LOCATION_PZONE": 0x300}.get(name, 0)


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


def _card_method(obj, method, args, env, ctx, node):
    if not isinstance(obj, dict) or obj.get("is_card") is not True:
        return _UNKNOWN
    ident = obj["ident"]
    t = ident.get("type", 0)
    if method == "IsSetCard":
        v = _eval(args[0], env, ctx) if args else None
        return _num(v) and bool(ident.get("setcode", 0) & int(v))
    if method == "IsType":
        v = _eval(args[0], env, ctx) if args else None
        return _num(v) and bool(t & int(v))
    if method == "IsRace":
        v = _eval(args[0], env, ctx) if args else None
        return _num(v) and bool(ident.get("race_id", 0) & int(v))
    if method == "IsAttribute":
        v = _eval(args[0], env, ctx) if args else None
        return _num(v) and bool(ident.get("attr_id", 0) & int(v))
    if method == "IsCode":
        v = _eval(args[0], env, ctx) if args else None
        return _num(v) and int(ident.get("code", 0)) == int(v)
    if method == "IsLocation":
        v = _eval(args[0], env, ctx) if args else None
        return _num(v) and bool(int(obj.get("loc_bit", 0)) & int(v))
    if method == "IsControler":
        v = _eval(args[0], env, ctx) if args else None
        return obj.get("controler") == v
    if method in ("IsFaceup", "IsFacedown"):
        fu = obj.get("faceup", True)
        return fu if method == "IsFaceup" else (not fu)
    if method in ("IsMonster", "IsSpell", "IsTrap"):
        m = {"IsMonster": ID.TYPE_MONSTER, "IsSpell": ID.TYPE_SPELL,
             "IsTrap": ID.TYPE_TRAP}[method]
        return bool(t & m)
    if method == "IsExtraDeckMonster":
        return bool(t & (ID.TYPE_FUSION | ID.TYPE_SYNCHRO | ID.TYPE_XYZ
                         | ID.TYPE_LINK))
    if method == "IsTuner":
        return bool(t & ID.TYPE_TUNER)
    if method in ("IsAbleToHand", "IsDiscardable", "IsReleasable",
                  "IsAbleToRemove", "IsAbleToDeck", "IsPublic",
                  "IsSpecialSummonable", "IsSummonable", "IsMSetable",
                  "IsSSetable", "IsCanBeSpecialSummoned",
                  "IsAbleToGraveAsCost", "IsAbleToExtra"):
        return True
    if method.startswith("IsAbleTo"):
        return True
    if method in ("GetLevel", "GetOriginalLevel"):
        return ident.get("level", 0)
    if method == "GetRank":
        return ident.get("rank", 0)
    if method == "GetLink":
        return ident.get("link", 0)
    if method in ("GetAttack", "GetBaseAttack"):
        return ident.get("atk_raw", 0)
    if method in ("GetDefense", "GetBaseDefense"):
        return ident.get("def_raw", 0)
    if method == "GetControler":
        return obj.get("controler")
    if method == "GetLocation":
        return obj.get("loc_bit", 0)
    if method == "GetSequence":
        return 0
    if method in ("GetFieldID", "GetRealFieldID"):
        return 0
    if method == "IsRelateToEffect":
        return True
    if method in ("IsDisabled", "IsForbidden", "IsOriginalType"):
        return False
    if method in ("GetOriginalRace",):
        return ident.get("race_id", 0)
    if method in ("GetOriginalAttribute",):
        return ident.get("attr_id", 0)
    return _UNKNOWN


def _eg_method(obj, method, args, env, ctx, node):
    if obj.get("is_eg") is not True:
        return _UNKNOWN
    items = obj["items"]
    if method == "IsExists":
        filt = args[0] if args else None
        mn = _eval(args[1], env, ctx) if len(args) > 1 else 1
        if not _num(mn):
            mn = 1
        cnt = 0
        for it in items:
            env2 = dict(env)
            env2["c"] = _as_card(it, env, ctx, it.get("loc_bit", 0),
                                 it.get("controler"))
            r = _eval_filter_expr(filt, env2, ctx, it)
            if r is True:
                cnt += 1
            elif r is _UNKNOWN:
                return _UNKNOWN
        return cnt >= int(mn)
    if method == "IsContains":
        v = _eval(args[0], env, ctx) if args else None
        return any(it.get("code") == v for it in items)
    if method == "GetCount":
        return len(items)
    if method == "GetFirst":
        return items[0] if items else None
    return _UNKNOWN


def _duel_call(name, args, env, ctx):
    def ev(i):
        return _eval(args[i], env, ctx) if i < len(args) else None
    if name == "GetFieldGroupCount":
        owner = ev(0)
        loc = ev(1)
        locs = _names_for_bits(loc)
        cards = _candidate_by_zone(ctx, owner, locs)
        return len(cards)
    if name == "GetLocationCount":
        owner = ev(0)
        if owner != ctx.viewer:
            return 0
        st = ctx.state or {}
        side = "self" if owner == ctx.viewer else "opp"
        n = len((st.get("field") or {}).get(side, []))
        return max(0, 5 - n)
    if name in ("IsExistingMatchingCard", "IsExistingTarget"):
        filt = args[0] if args else None
        owner = ev(1) if name == "IsExistingMatchingCard" else ctx.viewer
        loc = ev(2) if name == "IsExistingMatchingCard" else None
        locs = _names_for_bits(loc) if loc is not None else ["ALL"]
        mn = ev(3) if name == "IsExistingMatchingCard" else (ev(1) or 1)
        if not _num(mn):
            mn = 1
        cards = _candidate_by_zone(ctx, owner, locs)
        cnt = 0
        for it in cards:
            env2 = dict(env)
            env2["c"] = _as_card(it, env, ctx, _first_loc_bit(locs), owner)
            r = _eval_filter_expr(filt, env2, ctx, it)
            if r is True:
                cnt += 1
            elif r is _UNKNOWN:
                return _UNKNOWN
        return cnt >= int(mn)
    if name == "GetFlagEffect":
        return 0
    if name == "IsPlayerCanSpecialSummonMonster":
        return True
    if name in ("SelectMatchingCard", "SelectTarget", "GetMatchingGroup",
                "GetValidCard", "SelectCard", "CheckReleaseGroup"):
        return []
    if name in ("Hint", "SetOperationInfo", "RegisterFlagEffect",
                "IsExistingTarget"):
        return None
    return _UNKNOWN


_LOC_BY_BIT = {0x01: "LOCATION_DECK", 0x02: "LOCATION_HAND",
               0x04: "LOCATION_MZONE", 0x08: "LOCATION_SZONE",
               0x0C: "LOCATION_ONFIELD", 0x10: "LOCATION_GRAVE",
               0x20: "LOCATION_REMOVED", 0x40: "LOCATION_EXTRA",
               0x100: "LOCATION_FZONE"}


def _first_loc_bit(locs):
    for nm in locs or ():
        b = _loc_bit(nm)
        if b:
            return b
    return 0x04


def _names_for_bits(bits):
    if not _num(bits):
        return []
    out = []
    for b, nm in _LOC_BY_BIT.items():
        if bits & b:
            out.append(nm)
    if not out:
        out = ["LOCATION_MZONE", "LOCATION_HAND", "LOCATION_GRAVE",
               "LOCATION_DECK", "LOCATION_EXTRA", "LOCATION_REMOVED"]
    return out


def _eval_filter_expr(expr, env, ctx, cand):
    fn = resolve_fn(ctx.doc, expr, ctx.cid)
    if fn is not None:
        env2 = dict(env)
        if not (isinstance(cand, dict) and cand.get("is_card")):
            cand = _as_card(cand, env, ctx)
        env2["c"] = cand
        return _run_fn(fn, env2, ctx)
    return _eval(expr, env, ctx)


def _as_card(ident, env, ctx, loc_bit=0, controler=None, faceup=True):
    return {"is_card": True, "ident": ident, "loc_bit": loc_bit,
            "controler": ctx.viewer if controler is None else controler,
            "faceup": faceup, "code": ident.get("code", 0)}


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
