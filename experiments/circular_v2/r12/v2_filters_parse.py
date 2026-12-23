"""Filter parsing from V2 AST expressions."""
from ..r8.filter_consts import ATTR_BITS, LOCATION_BITS, RACE_BITS, TYPE_BITS
from . import v2_ast as A

_CONST_CACHE = {}


def load_constants(conn):
    """Parse constant.lua top_body assignments into {name: int}."""
    key = id(conn)
    if key in _CONST_CACHE:
        return _CONST_CACHE[key]
    import json
    row = conn.execute(
        "select json from v2_script where path='script/constant.lua'"
    ).fetchone()
    out = {}
    if row:
        doc = json.loads(row[0])
        for n in A.walk(doc.get("top_body")):
            if n.get("node") != "Assign":
                continue
            tg = n.get("targets") or []
            vs = n.get("values") or []
            if len(tg) == 1 and len(vs) == 1 and \
                    tg[0].get("node") == "Name" and \
                    vs[0].get("node") == "Lit" and \
                    isinstance(vs[0].get("value"), int):
                out[tg[0]["id"]] = vs[0]["value"]
    _CONST_CACHE[key] = out
    return out


def resolve_int(expr, consts, aliases=None):
    if not isinstance(expr, dict):
        return None
    k = expr.get("node")
    if k == "Lit" and isinstance(expr.get("value"), int):
        return expr["value"]
    if k == "ConstRef":
        return consts.get(expr.get("name"))
    if k == "Name":
        return (aliases or {}).get(expr.get("id"))
    if k == "Paren":
        return resolve_int(expr.get("expr"), consts, aliases)
    if k == "UnOp" and expr.get("op") == "-":
        v = resolve_int(expr.get("operand"), consts, aliases)
        return -v if isinstance(v, int) else None
    if k == "BinOp":
        l = resolve_int(expr.get("lhs"), consts, aliases)
        r = resolve_int(expr.get("rhs"), consts, aliases)
        if isinstance(l, int) and isinstance(r, int):
            op = expr.get("op")
            if op == "+":
                return l + r
            if op == "|":
                return l | r
            if op == "&":
                return l & r
            if op == "-":
                return l - r
    return None


def _empty():
    return {"type_groups": [], "race_groups": [], "attr_groups": [],
            "setcards": [], "codes": [], "not_codes": [],
            "level_min": None, "level_max": None, "level_eq": None,
            "rank_min": None, "rank_max": None, "rank_eq": None,
            "link_min": None, "link_max": None, "link_eq": None,
            "attack_min": None, "attack_max": None,
            "defense_min": None, "defense_max": None,
            "tuner": None, "faceup": None, "locations": [],
            "abilities": [], "negated": [], "raw": []}


def _add_compare(f, method, op, value):
    field = {"GetLevel": "level", "GetOriginalLevel": "level",
             "GetRank": "rank", "GetLink": "link",
             "GetAttack": "attack", "GetBaseAttack": "attack",
             "GetDefense": "defense", "GetBaseDefense": "defense"}.get(method)
    if not field or not isinstance(value, int):
        return
    if op in ("<", "<="):
        key = field + "_max"
        f[key] = value if f.get(key) is None else min(f[key], value)
    elif op in (">", ">="):
        key = field + "_min"
        f[key] = value if f.get(key) is None else max(f[key], value)
    elif op == "==":
        f[field + "_eq"] = value


def _group_consts(args, consts, table):
    bits, names = 0, []
    for c in A.const_names(args):
        if c in table:
            bits |= table[c]
            names.append(c)
    for a in args or ():
        v = resolve_int(a, consts)
        if isinstance(v, int) and v and not names:
            bits |= v
    return {"names": names, "bits": bits}


def _scan(node, consts, aliases, f, neg=False):
    if isinstance(node, list):
        for x in node:
            _scan(x, consts, aliases, f, neg)
        return
    if not isinstance(node, dict):
        return
    k = node.get("node")
    if k == "UnOp" and node.get("op") == "not":
        _scan(node.get("operand"), consts, aliases, f, True)
        return
    if k == "BinOp":
        ops = ("<", "<=", ">", ">=", "==", "~=")
        if node.get("op") in ops:
            lhs, rhs = node.get("lhs"), node.get("rhs")
            for a, b in ((lhs, rhs), (rhs, lhs)):
                if isinstance(a, dict) and a.get("node") == "Invoke" and \
                        a.get("method") in ("GetLevel", "GetOriginalLevel",
                                            "GetRank", "GetLink", "GetAttack",
                                            "GetBaseAttack", "GetDefense",
                                            "GetBaseDefense"):
                    v = resolve_int(b, consts, aliases)
                    op = node.get("op")
                    if op == "~=" and isinstance(v, int):
                        continue
                    _add_compare(f, a.get("method"), op, v)
        _scan(node.get("lhs"), consts, aliases, f, neg)
        _scan(node.get("rhs"), consts, aliases, f, neg)
        return
    if k == "Invoke":
        m = node.get("method")
        args = node.get("args") or ()
        if m in ("IsType", "IsAllTypes"):
            g = _group_consts(args, consts, TYPE_BITS)
            if g["bits"]:
                (f["negated"] if neg else f["type_groups"]).append(
                    {"mask": g["bits"], "names": g["names"],
                     "all": m == "IsAllTypes"})
        elif m == "IsRace":
            g = _group_consts(args, consts, RACE_BITS)
            if g["bits"]:
                (f["negated"] if neg else f["race_groups"]).append(g)
        elif m == "IsAttribute":
            g = _group_consts(args, consts, ATTR_BITS)
            if g["bits"]:
                (f["negated"] if neg else f["attr_groups"]).append(g)
        elif m == "IsSetCard":
            v = resolve_int(args[0], consts, aliases) if args else None
            if isinstance(v, int):
                (f["negated"] if neg else f["setcards"]).append(v)
        elif m == "IsCode":
            v = resolve_int(args[0], consts, aliases) if args else None
            if isinstance(v, int):
                (f["negated"] if neg else f["codes"]).append(v)
        elif m == "IsLocation":
            for c in A.const_names(args):
                if c in LOCATION_BITS:
                    f["locations"].append(c)
        elif m == "IsTuner":
            f["tuner" if not neg else "negated"] = (not neg) or True
            if neg:
                f["tuner"] = False
            else:
                f["tuner"] = True
        elif m == "IsFaceup":
            f["faceup"] = not neg
        elif m == "IsFacedown":
            f["faceup"] = neg
        elif m in ("IsMonster", "IsSpell", "IsTrap", "IsExtraDeckMonster"):
            tm = {"IsMonster": "TYPE_MONSTER", "IsSpell": "TYPE_SPELL",
                  "IsTrap": "TYPE_TRAP",
                  "IsExtraDeckMonster": "TYPE_FUSION"}.get(m)
            if tm and not neg:
                f["type_groups"].append({"mask": TYPE_BITS[tm],
                                         "names": [tm], "all": False})
        elif m and m.startswith("IsAbleTo"):
            if not neg:
                f["abilities"].append(m)
        elif m in ("IsSummonable", "IsSpecialSummonable", "IsMSetable",
                   "IsSSetable", "IsCanBeSpecialSummoned", "IsReleasable",
                   "IsDiscardable", "IsPublic", "IsDisabled", "IsForbidden"):
            if not neg:
                f["abilities"].append(m)
        _scan(node.get("obj"), consts, aliases, f, neg)
        _scan(args, consts, aliases, f, neg)
        return
    for k2, v in node.items():
        if k2 in ("node", "span"):
            continue
        if isinstance(v, (dict, list)):
            _scan(v, consts, aliases, f, neg)
