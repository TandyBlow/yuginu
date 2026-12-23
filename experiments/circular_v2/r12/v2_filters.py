"""Generic card-filter extraction from V2 AST and matching against card meta."""
from ..r8.filter_consts import ATTR_BITS, LOCATION_BITS, RACE_BITS, TYPE_BITS
from . import v2_ast as A
from .v2_filters_parse import (load_constants, resolve_int, _empty,
                               _add_compare, _group_consts, _scan, _CONST_CACHE)

_CONST_CACHE = {}

_DECODE_LEVEL = lambda m: (m["level_raw"] & 0xFF
                           if m["type"] & TYPE_BITS["TYPE_PENDULUM"]
                           else m["level_raw"])


def analyze_filter_fn(fn, resolve_fn, consts, aliases=None):
    f = _empty()
    if not isinstance(fn, dict):
        return f
    _scan(fn.get("body"), consts, aliases or {}, f)
    return f


def analyze_filter_expr(expr, resolve_fn, consts, aliases=None, depth=0):
    """Analyze a filter argument (function ref, FuncLit, wrapper, aux.TRUE)."""
    if expr is None or depth > 4:
        return _empty()
    if not isinstance(expr, dict):
        return _empty()
    k = expr.get("node")
    if A.is_aux_true(expr):
        return _empty()
    d = A.dotted(expr)
    if d:
        if d.startswith("Card."):
            f = _empty()
            if d.split(".", 1)[1].startswith("IsAbleTo"):
                f["abilities"].append(d.split(".", 1)[1])
            return f
        fn = resolve_fn(d)
        if fn:
            return analyze_filter_fn(fn, resolve_fn, consts, aliases)
        return _empty()
    if k == "FuncLit":
        return analyze_filter_fn(expr, resolve_fn, consts, aliases)
    if k == "Call":
        callee = expr.get("callee")
        cd = A.dotted(callee)
        args = expr.get("args") or ()
        if cd and cd.split(".")[-1] in (
                "NecroValleyFilter", "TargetBoolFunction", "FilterBoolFunction",
                "ExceptThisCard", "ExceptTrap", "AND", "OR"):
            if cd.endswith("OR"):
                pass
            elif cd.endswith("AND"):
                pass
            else:
                for a in args:
                    sub = analyze_filter_expr(a, resolve_fn, consts, aliases,
                                              depth + 1)
                    if not _is_empty(sub):
                        return sub
            # fall through to scan
        f = _empty()
        _scan(expr, consts, aliases or {}, f)
        return f
    if k == "Invoke":
        f = _empty()
        _scan(expr, consts, aliases or {}, f)
        return f
    return _empty()


def _is_empty(f):
    return not any(v for k, v in f.items()
                   if k not in ("level_min", "level_max", "level_eq", "rank_min",
                                "rank_max", "rank_eq", "link_min", "link_max",
                                "link_eq", "attack_min", "attack_max",
                                "defense_min", "defense_max", "tuner", "faceup")
                   ) and f.get("tuner") is None and f.get("faceup") is None and \
        all(f.get(k) is None for k in ("level_min", "level_max", "level_eq",
                                       "rank_min", "rank_max", "rank_eq",
                                       "link_min", "link_max", "link_eq",
                                       "attack_min", "attack_max",
                                       "defense_min", "defense_max"))


def filter_is_empty(f):
    return _is_empty(f or {})


def match_filter(meta, f):
    """Match card metadata dict against an extracted filter."""
    if not f or filter_is_empty(f):
        return True
    typ = int(meta.get("type", 0))
    for g in f.get("type_groups") or ():
        if g.get("all"):
            if (typ & g["mask"]) != g["mask"]:
                return False
        elif (typ & g["mask"]) == 0:
            return False
    for g in f.get("race_groups") or ():
        if (int(meta.get("race", 0)) & g["bits"]) == 0:
            return False
    for g in f.get("attr_groups") or ():
        if (int(meta.get("attribute", 0)) & g["bits"]) == 0:
            return False
    sc = int(meta.get("setcode", 0))
    for s in f.get("setcards") or ():
        if (sc & s) != s and (sc & 0xFFFF) != (s & 0xFFFF):
            return False
    for c in f.get("codes") or ():
        if int(meta.get("id", 0)) != int(c):
            return False
    lv = _DECODE_LEVEL(meta)
    for prefix, val in (("level", lv), ("rank", lv), ("link", lv),
                        ("attack", int(meta.get("atk", 0))),
                        ("defense", int(meta.get("def", 0)))):
        if f.get(prefix + "_min") is not None and val < f[prefix + "_min"]:
            return False
        if f.get(prefix + "_max") is not None and val > f[prefix + "_max"]:
            return False
        if f.get(prefix + "_eq") is not None and val != f[prefix + "_eq"]:
            return False
    if f.get("tuner") is True and not (typ & TYPE_BITS["TYPE_TUNER"]):
        return False
    return True


def describe_filter(f):
    """Compact human-readable filter description."""
    if not f:
        return ""
    parts = []
    for g in f.get("type_groups") or ():
        parts.append("+".join(g.get("names") or [f"0x{g['mask']:x}"]))
    for g in f.get("race_groups") or ():
        parts.append("|".join(g.get("names") or [f"0x{g['bits']:x}"]))
    for g in f.get("attr_groups") or ():
        parts.append("|".join(g.get("names") or [f"0x{g['bits']:x}"]))
    for s in f.get("setcards") or ():
        parts.append(f"setcode=0x{s:x}")
    for c in f.get("codes") or ():
        parts.append(f"code={c}")
    for key, label in (("level", "Lv"), ("rank", "Rank"), ("link", "Link"),
                       ("attack", "ATK"), ("defense", "DEF")):
        if f.get(key + "_min") is not None:
            parts.append(f"{label}>={f[key + '_min']}")
        if f.get(key + "_max") is not None:
            parts.append(f"{label}<={f[key + '_max']}")
        if f.get(key + "_eq") is not None:
            parts.append(f"{label}={f[key + '_eq']}")
    if f.get("tuner") is True:
        parts.append("tuner")
    if f.get("faceup") is True:
        parts.append("faceup")
    if f.get("faceup") is False:
        parts.append("facedown")
    for a in f.get("abilities") or ():
        parts.append(a)
    return " AND ".join(parts)
