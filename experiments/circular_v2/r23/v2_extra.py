"""Extract trigger conditions and restriction predicates from raw V2 scripts."""
from functools import lru_cache

from . import v2_eval as E

LOCK_CODES = {
    "EFFECT_CANNOT_SPECIAL_SUMMON": "cannot_special_summon",
    "EFFECT_CANNOT_SUMMON": "cannot_normal_summon",
    "EFFECT_CANNOT_MSET": "cannot_mset",
    "EFFECT_CANNOT_SSET": "cannot_sset",
    "EFFECT_CANNOT_ACTIVATE": "cannot_activate",
    "EFFECT_CANNOT_BE_EFFECT_TARGET": "cannot_be_target",
    "EFFECT_CANNOT_ATTACK_ANNOUNCE": "cannot_attack",
    "EFFECT_CANNOT_ATTACK": "cannot_attack",
}

_ATTR_NAMES = ("SetType", "SetRange", "SetCode", "SetProperty",
               "SetTargetRange", "SetCondition", "SetTarget", "SetReset",
               "SetCountLimit", "SetOperationInfo", "SetLabelObject")


def _attr_map(eff):
    out = {}
    for a in eff.get("attrs") or ():
        out.setdefault(a.get("set"), []).append(a.get("args") or [])
    return out


@lru_cache(maxsize=4096)
def _analyze(cid):
    doc = E.raw_doc(cid)
    if not doc:
        return {"effects": {}, "conditions": {}, "locks": [],
                "procedures": []}
    conds, locks, effects = {}, [], {}
    for eff in doc.get("effects") or ():
        nid = eff.get("node_id")
        am = _attr_map(eff)
        codes = []
        for args in am.get("SetCode", []):
            for a in args:
                if isinstance(a, dict) and a.get("node") == "ConstRef":
                    codes.append(a.get("name"))
        cond_arg = None
        for args in am.get("SetCondition", []):
            if args:
                cond_arg = args[0]
                break
        cond_fn = E.resolve_fn(doc, cond_arg, cid) if cond_arg else None
        cond_name = _fn_name(cond_arg)
        if cond_fn is None and (eff.get("handlers") or {}).get("condition"):
            hp = eff["handlers"]["condition"]
            cond_name = hp.split("/")[-1] if isinstance(hp, str) else None
            fns = doc.get("functions") or {}
            cond_fn = fns.get(cond_name) if cond_name else None
        if cond_fn is not None:
            conds[nid] = {"fn_name": cond_name, "fn": cond_fn,
                          "span": eff.get("span"), "codes": codes}
        # lock targeting
        target_arg = None
        for args in am.get("SetTarget", []):
            if args:
                target_arg = args[0]
                break
        lock_code = next((c for c in codes if c in LOCK_CODES), None)
        if lock_code:
            tfn = E.resolve_fn(doc, target_arg, cid) if target_arg else None
            tname = _fn_name(target_arg)
            if tfn is None and (eff.get("handlers") or {}).get("target"):
                hp = eff["handlers"]["target"]
                tname = hp.split("/")[-1] if isinstance(hp, str) else None
                tfn = (doc.get("functions") or {}).get(tname) if tname else None
            ranges = []
            for args in am.get("SetTargetRange", []):
                vals = [a.get("value") for a in args
                        if isinstance(a, dict) and a.get("node") == "Lit"]
                if vals:
                    ranges.append(vals)
            reset = any(_mentions_reset(a) for args in am.get("SetReset", [])
                        for a in args if isinstance(a, dict))
            locks.append({
                "card": int(cid), "effect": nid, "code": lock_code,
                "kind": LOCK_CODES[lock_code], "fn_name": tname,
                "fn": tfn, "target_range": ranges,
                "span": eff.get("span"), "turn": reset,
                "serial": bool(tfn is not None),
            })
        effects[nid] = {"codes": codes, "span": eff.get("span"),
                        "attrs": {k: len(v) for k, v in am.items()}}
    procs = []
    for n in E._walk(doc.get("top_body")):
        if n.get("node") == "Call":
            cal = (n.get("callee") or {})
            if cal.get("node") == "Field" and \
                    str(cal.get("name", "")).startswith("Add") and \
                    "Procedure" in str(cal.get("name", "")):
                procs.append(cal.get("name"))
        elif n.get("node") == "CallStep":
            ex = n.get("expr") or {}
            if ex.get("node") == "Call":
                cal = ex.get("callee") or {}
                if cal.get("node") == "Field" and \
                        "Procedure" in str(cal.get("name", "")):
                    procs.append(cal.get("name"))
    return {"effects": effects, "conditions": conds, "locks": locks,
            "procedures": sorted(set(procs))}


def _fn_name(arg):
    if not isinstance(arg, dict):
        return None
    if arg.get("node") == "Field":
        obj = arg.get("obj") or {}
        return ("%s.%s" % (obj.get("id"), arg.get("name"))
                if obj.get("node") == "Name" else arg.get("name"))
    if arg.get("node") == "Name":
        return arg.get("id")
    if arg.get("node") == "FuncLit":
        return "<inline>"
    return None


def _mentions_reset(node):
    for n in E._walk(node):
        if n.get("node") == "ConstRef" and \
                n.get("name") in ("RESET_PHASE", "PHASE_END"):
            return True
    return False


def trigger_condition(cid, node_id):
    info = _analyze(int(cid))["conditions"].get(node_id)
    return dict(info) if info else None


def locks(cid):
    return [dict(x) for x in _analyze(int(cid))["locks"]]


def procedures(cid):
    return list(_analyze(int(cid))["procedures"])


def has_v2(cid):
    return E.raw_doc(int(cid)) is not None


def eval_lock_allowed(lock, ident, zone="mzone", state=None, viewer=0,
                      cid=None):
    """Return True if ident is allowed by this lock at zone; None unknown."""
    if lock.get("code") == "EFFECT_CANNOT_SPECIAL_SUMMON" and zone != "extra":
        # Location-aware predicates may still restrict other zones; only
        # skip the extra-only locks if clearly extra-scoped.
        pass
    fn = lock.get("fn")
    if fn is None:
        return None if not lock.get("serial") else None
    loc_bit = {"extra": 0x40, "hand": 0x02, "deck": 0x01, "grave": 0x10,
               "removed": 0x20, "mzone": 0x04, "szone": 0x08}[zone]
    ctx = E.Ctx(cid or lock["card"], state=state or {}, viewer=viewer)
    env = {"e": {"is_effect": True}, "tp": viewer, "eg": {"is_eg": True,
                                                          "items": []}}
    r = E.eval_filter_on_ident(fn, ctx, ident, loc_bit, viewer, True,
                               env_extra=env)
    if r is True:
        return False
    if r is False:
        return True
    return None


_ATTR_BITS = {"ATTRIBUTE_EARTH": 1, "ATTRIBUTE_WATER": 2, "ATTRIBUTE_FIRE": 4,
              "ATTRIBUTE_WIND": 8, "ATTRIBUTE_LIGHT": 16,
              "ATTRIBUTE_DARK": 32, "ATTRIBUTE_DIVINE": 64}


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def _const_bits(arg):
    if not isinstance(arg, dict):
        return 0, []
    if arg.get("node") == "ConstRef":
        nm = arg.get("name") or ""
        return _ATTR_BITS.get(nm, 0), [nm]
    if arg.get("node") == "BinOp" and arg.get("op") in ("+", "|"):
        b1, n1 = _const_bits(arg.get("lhs"))
        b2, n2 = _const_bits(arg.get("rhs"))
        return b1 | b2, n1 + n2
    return 0, []


def _empty_filter():
    return {"type_groups": [], "race_groups": [], "attr_groups": [],
            "setcards": [], "codes": [], "not_codes": [], "negated": [],
            "level_min": None, "level_max": None, "level_eq": None,
            "rank_min": None, "rank_max": None, "rank_eq": None,
            "link_min": None, "link_max": None, "link_eq": None,
            "attack_min": None, "attack_max": None, "attack_eq": None,
            "defense_min": None, "defense_max": None, "defense_eq": None,
            "tuner": None, "faceup": None, "locations": [], "abilities": [],
            "raw": []}


def _expr_to_filter(expr, f):
    if not isinstance(expr, dict):
        return
    nd = expr.get("node")
    if nd == "BinOp" and expr.get("op") == "and":
        _expr_to_filter(expr.get("lhs"), f)
        _expr_to_filter(expr.get("rhs"), f)
    elif nd == "BinOp" and expr.get("op") == "or":
        sub = _empty_filter()
        _expr_to_filter(expr.get("lhs"), sub)
        _expr_to_filter(expr.get("rhs"), sub)
        if sub["attr_groups"]:
            f["attr_groups"].extend(sub["attr_groups"])
        if sub["race_groups"]:
            f["race_groups"].extend(sub["race_groups"])
        if sub["type_groups"]:
            f["type_groups"].extend(sub["type_groups"])
        if sub["setcards"]:
            f["setcards"].extend(sub["setcards"])
    elif nd == "UnOp" and expr.get("op") == "not":
        op = expr.get("operand") or {}
        if op.get("node") == "Invoke" and op.get("method") == "IsFaceup":
            f["faceup"] = False
    elif nd == "Invoke":
        method = expr.get("method")
        args = expr.get("args") or []
        if method == "IsSetCard" and args:
            a = args[0]
            if a.get("node") == "Lit":
                f["setcards"].append(a.get("value"))
            else:
                bits, _ = _const_bits(a)
                if bits:
                    f["setcards"].append(bits)
        elif method == "IsType" and args:
            bits, names = _const_bits(args[0])
            if bits:
                f["type_groups"].append({"mask": bits, "names": names,
                                         "all": False})
        elif method == "IsRace" and args:
            bits, names = _const_bits(args[0])
            if bits:
                f["race_groups"].append({"bits": bits, "names": names})
        elif method == "IsAttribute" and args:
            bits, names = _const_bits(args[0])
            if bits:
                f["attr_groups"].append({"bits": bits, "names": names})
        elif method == "IsTuner":
            f["tuner"] = True
        elif method == "IsFaceup":
            f["faceup"] = True
        elif method == "IsLevel" and args and args[0].get("node") == "Lit":
            f["level_eq"] = args[0].get("value")


def _filter_from_fn(fn, doc, cid):
    if not isinstance(fn, dict):
        return None
    body = (fn.get("body") or {}).get("body") or []
    for st in body:
        if st.get("node") == "ReturnStep":
            for v in st.get("values") or []:
                f = _empty_filter()
                _expr_to_filter(v, f)
                if not all(f.get(k) in (None, [], False) for k in
                           ("type_groups", "race_groups", "attr_groups",
                            "setcards", "codes", "not_codes", "level_eq",
                            "level_min", "level_max", "tuner")):
                    return f
    return None


def trigger_summary(cid, node_id):
    doc = E.raw_doc(int(cid))
    if not doc:
        return None
    eff = None
    for e in doc.get("effects") or ():
        if e.get("node_id") == node_id:
            eff = e
            break
    if eff is None:
        return None
    fn = None
    h = eff.get("handlers") or {}
    if h.get("condition"):
        nm = h["condition"].split("/")[-1]
        fn = (doc.get("functions") or {}).get(nm)
    if fn is None:
        cond_arg = None
        for a in (eff.get("attrs") or ()):
            if a.get("set") == "SetCondition" and a.get("args"):
                cond_arg = a["args"][0]
                break
        if cond_arg:
            fn = E.resolve_fn(doc, cond_arg, int(cid))
    if fn is None:
        return None
    out = {"exclude_self": False, "min_count": 1, "filter": None,
           "source": "v2:condition_fn"}
    for nd in _walk(fn):
        if nd.get("node") == "Invoke" and nd.get("method") == "IsExists":
            args = nd.get("args") or []
            if len(args) >= 2 and args[0].get("node") == "Field":
                fname = "%s.%s" % (args[0]["obj"].get("id"),
                                   args[0].get("name"))
                ffn = (doc.get("functions") or {}).get(fname)
                if ffn is None:
                    ffn = E.resolve_fn(doc, args[0], int(cid))
                flt = _filter_from_fn(ffn, doc, int(cid))
                if flt:
                    out["filter"] = flt
                if args[1].get("node") == "Lit":
                    out["min_count"] = int(args[1].get("value") or 1)
        if nd.get("node") == "Invoke" and nd.get("method") == "IsContains":
            out["exclude_self"] = True
    if out["filter"] is None:
        return None
    return out


def cost_attribute_hints(cid, node_id):
    doc = E.raw_doc(int(cid))
    if not doc:
        return None
    eff = None
    for e in doc.get("effects") or ():
        if e.get("node_id") == node_id:
            eff = e
            break
    if eff is None:
        return None
    h = eff.get("handlers") or {}
    fname = None
    for key in ("cost", "target"):
        if h.get(key):
            fname = h[key].split("/")[-1]
            break
    if not fname:
        return None
    fn = (doc.get("functions") or {}).get(fname)
    if fn is None:
        return None
    const_names = [nd.get("name") for nd in _walk(fn)
                   if nd.get("node") == "ConstRef"]
    if "LOCATION_HAND" not in const_names:
        return None
    fns = doc.get("functions") or {}
    scan = [fn]
    for nd in _walk(fn):
        if nd.get("node") == "Field" and nd.get("obj", {}).get("node") == "Name":
            nm = "%s.%s" % (nd["obj"].get("id"), nd.get("name"))
            sub = fns.get(nm)
            if sub is not None and sub not in scan:
                scan.append(sub)
    bits, names, min_count = 0, [], 1
    for sub in scan:
        for nd in _walk(sub):
            if nd.get("node") == "Invoke" and nd.get("method") == "IsAttribute":
                args = nd.get("args") or []
                if args:
                    b, ns = _const_bits(args[0])
                    bits |= b
                    for n in ns:
                        if n not in names:
                            names.append(n)
            if nd.get("node") == "Invoke" and nd.get("method") == "CheckSubGroup":
                args = nd.get("args") or []
                for a in args:
                    if a.get("node") == "ConstRef":
                        b, ns = _const_bits(a)
                        bits |= b
                        for n in ns:
                            if n not in names:
                                names.append(n)
                nums = [a.get("value") for a in args
                        if a.get("node") == "Lit" and isinstance(a.get("value"),
                                                                 int)]
                if nums:
                    min_count = max(1, nums[0])
    if not bits:
        return None
    return {"attrs": names, "bits": bits, "min_count": min_count,
            "zones": ["hand"], "source": "v2:cost_attribute_hints"}
