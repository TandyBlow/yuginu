"""Eligibility checks and concrete bindings for compiled actions."""
from . import cards as C
from . import filters as F
from . import materials as MT
from . import state as ST

from .costs import (_cands, _opp_count, _source_present, _where,
                     check_cost, matches)


def _target_clauses(action, group_kind):
    return [(i, r) for i, r in enumerate(action.get("R") or ())
            if r.get("k") == "exists" and r.get("owner") != "opponent"
            and r.get("targeting")] if group_kind == "target" else []


def precheck(s, action, optimistic=False):
    """Return (ok, reasons, ctx) for P clauses; R/C are checked in bindings."""
    reasons = []
    cid = action["card"]
    for p in action.get("P") or ():
        k = p.get("k")
        if k == "self_zone":
            ok, _ = _source_present(s, cid, action)
            if not ok:
                reasons.append("self_zone")
        elif k == "trap_ready":
            ent = next((x for x in s["szone"] if x["cid"] == cid), None)
            if ent is None:
                reasons.append("trap_not_set")
            elif p.get("needs_prior_turn", True) and int(ent.get("set_turn") or 0) >= s["turn"]:
                reasons.append("trap_set_this_turn")
        elif k == "field_slot":
            if p.get("owner", "self") == "self" and len(s["mzone"]) >= 5:
                reasons.append("mzone_full")
            elif p.get("owner") == "opponent" and s["opp"].get("mzone", 0) >= 5:
                reasons.append("opp_mzone_full")
        elif k == "count_limit":
            grp = p.get("group") or str(cid)
            if s["used"].get(grp, 0) >= int(p.get("n") or 1):
                reasons.append("count_limit")
        elif k == "trigger_event":
            ev = p.get("event")
            actor = p.get("actor")
            if ev:
                if actor == "opponent":
                    ok = ST.has_event(s, ev, None, side="opp")
                elif actor in ("any", None):
                    ok = (ST.has_event(s, ev, None, side="self") or
                          ST.has_event(s, ev, None, side="opp"))
                else:
                    ok = ST.has_event(s, ev, cid, side="self")
                if not ok:
                    reasons.append("no_trigger:" + str(ev))
        elif k in ("condition", "phase") and not p.get("modeled"):
            if not optimistic:
                reasons.append("unmodeled_condition:" + str(p.get("kind")))
        elif k == "timing":
            pass
    return (not reasons), reasons, {}


def _r_satisfied(s, r, optimistic):
    owner = r.get("owner") or "self"
    zones = r.get("zones") or ["ONFIELD"]
    filt = r.get("filter") or {}
    mn = int(r.get("min") or 1)
    if owner == "opponent":
        n = _opp_count(s, zones)
        if n >= mn:
            return True, True
        if optimistic and n >= 1:
            return True, True
        return False, False
    unmodeled = set(filt.get("unmodeled") or ())
    modeled = [k for k, v in filt.items() if k not in ("unmodeled",) and v]
    if not modeled and unmodeled == {"GetSequence"}:
        n = sum(1 for x in s["mzone"] if x.get("emz")) if "MZONE" in zones else 0
        if r.get("negated"):
            return n == 0, False
        return n >= mn, False
    cands = _cands(s, owner, zones, filt)
    if r.get("negated"):
        return len(cands) == 0, False
    if r.get("targeting"):
        return len(cands) >= 1, False
    return len(cands) >= mn, False


def enumerate_bindings(s, action, optimistic=False, limit=6):
    """Yield bindings (targets/costs/effect moves) or a failure reason."""
    ok, reasons, _ = precheck(s, action, optimistic)
    if not ok:
        return [], {"ok": False, "reasons": reasons}
    R = action.get("R") or ()
    or_groups = {}
    for p in action.get("P") or ():
        if p.get("k") == "any_exists":
            or_groups[p.get("group")] = p
    group_members = {}
    for i, r in enumerate(R):
        if r.get("or_group") is not None:
            group_members.setdefault(r["or_group"], []).append(i)
    sat = {}
    for i, r in enumerate(R):
        sat[i] = _r_satisfied(s, r, optimistic)
    for g, members in group_members.items():
        if members and not any(sat[i][0] for i in members):
            return [], {"ok": False, "reasons": ["any_exists_%s" % g]}
    for i, r in enumerate(R):
        if r.get("or_group") is not None:
            continue
        if not sat[i][0]:
            return [], {"ok": False,
                        "reasons": ["requires:%s:%s" % (r.get("owner"),
                                                        r.get("zones"))]}
    # target choices for targeting R clauses (OR group picks one option)
    target_choices = []
    used_groups = set()
    for i, r in enumerate(R):
        if r.get("owner") == "opponent" or not r.get("targeting"):
            continue
        g = r.get("or_group")
        if g is not None:
            if g in used_groups:
                continue
            used_groups.add(g)
            opts = []
            for j in group_members.get(g, []):
                rj = R[j]
                if rj.get("owner") == "opponent" or not rj.get("targeting"):
                    continue
                for c in _cands(s, rj.get("owner") or "self",
                                rj.get("zones") or ["ONFIELD"],
                                rj.get("filter") or {}):
                    opts.append(c)
            target_choices.append(opts[:limit] if opts else [None])
        else:
            cs = _cands(s, r.get("owner") or "self",
                        r.get("zones") or ["ONFIELD"],
                        r.get("filter") or {})
            target_choices.append(cs[:limit] if cs else [None])
    cost_choices = []
    src_zones = [z for p in action.get("P") or () if p.get("k") == "self_zone"
                 for z in p.get("zones") or ()]
    for c in action.get("C") or ():
        okc, opts = check_cost(s, action["card"], c, src_zones=src_zones)
        if not okc:
            return [], {"ok": False, "reasons": ["cost:" + str(c.get("cost"))]}
        cost_choices.append(opts[:limit])
    out = []

    def rec(ti, ci, acc):
        if len(out) >= limit:
            return
        if ti >= len(target_choices) and ci >= len(cost_choices):
            out.append(dict(acc))
            return
        if ti < len(target_choices):
            for x in target_choices[ti]:
                rec(ti + 1, ci, dict(acc, t_=acc.get("t_", []) + [x]))
            return
        for x in cost_choices[ci]:
            rec(ti, ci + 1, dict(acc, c_=acc.get("c_", []) + [x]))

    rec(0, 0, {})
    return out, {"ok": True, "reasons": [], "targets": target_choices,
                 "costs": cost_choices, "sat_opponent": [
                     i for i, r in enumerate(R) if r.get("owner") == "opponent"]}
