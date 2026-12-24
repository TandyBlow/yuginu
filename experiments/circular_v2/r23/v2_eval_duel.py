"""Duel namespace calls in the V2 AST evaluator."""
from .v2_eval_facts import (_as_card, _candidate_by_zone, _first_loc_bit,
                            _names_for_bits)
from .v2_eval_store import _UNKNOWN, _num
from .v2_eval_methods import _eval, _eval_filter_expr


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
