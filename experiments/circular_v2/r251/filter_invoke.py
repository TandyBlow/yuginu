"""Per-method filter extraction from Lua V2 Invoke nodes."""
from experiments.circular_v2.r12 import v2_ast as A
from experiments.circular_v2.r8.filter_consts import (ATTR_BITS, RACE_BITS,
                                                      TYPE_BITS)

CMP_FIELDS = {"GetLevel": "level", "GetOriginalLevel": "level",
              "GetRank": "rank", "GetLink": "link",
              "GetAttack": "attack", "GetBaseAttack": "attack",
              "GetDefense": "defense", "GetBaseDefense": "defense"}


def resolve_int(expr, consts, aliases):
    from experiments.circular_v2.r12.v2_filters_parse import resolve_int as R
    return R(expr, consts, aliases)


def _group(args, table, consts, aliases):
    bits, names = 0, []
    for c in A.const_names(args):
        if c in table:
            bits |= table[c]
            names.append(c)
    for a in args or ():
        v = resolve_int(a, consts, aliases)
        if isinstance(v, int) and v and not names:
            bits |= v
    return {"names": names, "bits": bits}


def _cmp(f, field, op, val, neg=False):
    if not isinstance(val, int) or neg:
        return
    if op in ("<", "<="):
        k, v = field + "_max", val - 1 if op == "<" else val
    elif op in (">", ">="):
        k, v = field + "_min", val + 1 if op == ">" else val
    else:
        k, v = field + "_eq", val
    if f.get(k) is None:
        f[k] = v
    elif k.endswith("_min"):
        f[k] = max(f[k], v)
    elif k.endswith("_max"):
        f[k] = min(f[k], v)
    else:
        f[k] = v


def invoke(node, f, neg, aliases, consts):
    m = node.get("method")
    args = node.get("args") or ()
    if m in ("IsType", "IsAllTypes"):
        g = _group(args, TYPE_BITS, consts, aliases)
        if g["bits"]:
            (f["negated"] if neg else f["type_groups"]).append(
                {"mask": g["bits"], "names": g["names"],
                 "all": m == "IsAllTypes"})
    elif m in ("IsRace", "IsLinkRace"):
        g = _group(args, RACE_BITS, consts, aliases)
        if g["bits"]:
            f["race_groups"].append(g)
    elif m in ("IsAttribute", "IsLinkAttribute"):
        g = _group(args, ATTR_BITS, consts, aliases)
        if g["bits"]:
            f["attr_groups"].append(g)
    elif m in ("IsSetCard", "IsFusionSetCard"):
        v = resolve_int(args[0], consts, aliases) if args else None
        if isinstance(v, int):
            f["setcards"].append(v)
    elif m in ("IsCode", "IsFusionCode"):
        v = resolve_int(args[0], consts, aliases) if args else None
        if isinstance(v, int):
            (f["not_codes"] if neg else f["codes"]).append(v)
    elif m == "IsLocation":
        for c in A.const_names(args):
            if c.startswith("LOCATION_"):
                f["locations"].append(c)
    elif m == "IsTuner":
        f["tuner"] = not neg
    elif m == "IsFaceup":
        f["faceup"] = not neg
    elif m == "IsFacedown":
        f["faceup"] = neg
    elif m in ("IsMonster", "IsSpell", "IsTrap", "IsExtraDeckMonster"):
        tm = {"IsMonster": "TYPE_MONSTER", "IsSpell": "TYPE_SPELL",
              "IsTrap": "TYPE_TRAP",
              "IsExtraDeckMonster": "TYPE_FUSION"}.get(m)
        if tm and not neg:
            f["type_groups"].append(
                {"mask": TYPE_BITS[tm], "names": [tm], "all": False})
    elif m in ("IsFusionType", "IsSynchroType", "IsXyzType", "IsLinkType"):
        g = _group(args, TYPE_BITS, consts, aliases)
        if g["bits"]:
            f["type_groups"].append(
                {"mask": g["bits"], "names": g["names"], "all": False})
    elif m in ("IsLevel", "IsRank", "IsLink", "IsAttack", "IsDefense"):
        v = resolve_int(args[0], consts, aliases) if args else None
        field = {"IsLevel": "level", "IsRank": "rank", "IsLink": "link",
                 "IsAttack": "attack", "IsDefense": "defense"}[m]
        _cmp(f, field, "==", v, neg)
    elif m in ("IsLevelBelow", "IsLevelAbove", "IsRankBelow", "IsRankAbove",
               "IsLinkBelow", "IsLinkAbove"):
        v = resolve_int(args[0], consts, aliases) if args else None
        field = "level" if "Level" in m else ("rank" if "Rank" in m else "link")
        if isinstance(v, int):
            _cmp(f, field, "<=" if "Below" in m else ">=", v)
    elif m in ("IsAttackBelow", "IsAttackAbove", "IsDefenseBelow",
               "IsDefenseAbove"):
        v = resolve_int(args[0], consts, aliases) if args else None
        field = "attack" if "Attack" in m else "defense"
        if isinstance(v, int):
            _cmp(f, field, "<=" if "Below" in m else ">=", v)
    elif m == "IsFaceupEx":
        f["faceup"] = True
    elif m == "IsOnField":
        f["locations"].append("LOCATION_ONFIELD")
    elif m == "IsCodeListed":
        f["unmodeled"].append("IsCodeListed")
    elif m in ("IsControler", "IsSummonType", "IsReason", "IsPosition",
               "IsPreviousLocation", "IsPreviousControler",
               "IsPreviousPosition", "GetSequence",
               "IsSummonLocation", "IsRelateToEffect", "IsHasEffect",
               "IsImmuneToEffect", "IsCanBeEffectTarget", "IsForbidden",
               "IsPublic", "IsExists", "CheckUniqueOnField",
               "IsCanBeFusionMaterial", "IsCanBeXyzMaterial",
               "IsCanBeSynchroMaterial", "IsCanBeLinkMaterial", "GetType"):
        f["unmodeled"].append(m)
    elif m and m.startswith("IsAbleTo"):
        if not neg:
            f["abilities"].append(m)
    elif m in ("IsCanBeSpecialSummoned", "IsSpecialSummonable", "IsSummonable",
               "IsMSetable", "IsSSetable", "IsReleasable"):
        if not neg:
            f["abilities"].append(m)
    elif m and (m.startswith("Is") or m.startswith("Check")):
        f["unmodeled"].append(str(m))
    return node.get("obj"), args
