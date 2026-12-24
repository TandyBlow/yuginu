"""Card/effect-group method evaluation and filter expression helper."""
from . import identity as ID
from .v2_eval_facts import (_as_card, _candidate_by_zone, _first_loc_bit,
                            _loc_bit, _names_for_bits)
from .v2_eval_store import _UNKNOWN, _num, resolve_fn


def _eval(node, env, ctx):
    from .v2_eval_expr import _eval as real_eval
    return real_eval(node, env, ctx)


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


def _eval_filter_expr(expr, env, ctx, cand):
    fn = resolve_fn(ctx.doc, expr, ctx.cid)
    if fn is not None:
        env2 = dict(env)
        if not (isinstance(cand, dict) and cand.get("is_card")):
            cand = _as_card(cand, env, ctx)
        env2["c"] = cand
        return _run_fn(fn, env2, ctx)
    return _eval(expr, env, ctx)
