"""Step matching and move application for route replay."""
from experiments.circular_v2.r25101 import formal_apply as FA
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101.route_match_common import (
    _concrete, _same_multiset, _spec_matches_pending, map_cid, map_list)
from experiments.circular_v2.r2510 import forward_rules as FR


def _result_matches(ns, spec, mapping):
    if not ns.get("steps"):
        return False
    s = ns["steps"][-1]
    op = spec.get("op")
    if op in ("activate", "trigger"):
        if map_cid(spec.get("card"), mapping) != s.get("card"):
            return False
        if spec.get("effect") != s.get("effect"):
            return False
        if spec.get("search") is not None:
            want = map_list(spec.get("search"), mapping)
            if not _same_multiset(want, s.get("search") or ()):
                return False
        if spec.get("targets") is not None:
            want = map_list(spec.get("targets"), mapping)
            if not _same_multiset(want, s.get("targets") or ()):
                return False
        if spec.get("materials") is not None:
            want = _concrete(map_list(spec.get("materials"), mapping))
            got = _concrete(s.get("materials") or ())
            if not set(want).issubset(set(got)):
                return False
            if spec.get("target") is not None and \
                    map_cid(spec.get("target"), mapping) != s.get("target"):
                return False
        if spec.get("discard") is not None:
            want = _concrete(map_list(spec.get("discard"), mapping))
            got = _concrete(s.get("discard") or ())
            if want and not set(want).issubset(set(got)):
                return False
        costs = spec.get("costs") or []
        want_c = [map_cid(c.get("cid"), mapping) for c in costs
                  if c.get("cid") is not None]
        if want_c:
            got_c = [c.get("cid") for c in s.get("costs") or []
                     if c.get("cid") is not None]
            if not set(want_c).issubset(set(got_c)):
                return False
        return True
    if op == "normal_summon":
        return s.get("op") == "normal_summon" and \
            s.get("card") == map_cid(spec.get("card"), mapping)
    if op and op.endswith("_summon"):
        tgt = map_cid(spec.get("target"), mapping)
        if s.get("op") != op or s.get("target") != tgt:
            return False
        want = _concrete(map_list(spec.get("materials"), mapping))
        got = _concrete(s.get("materials") or ())
        return set(want).issubset(set(got))
    return True


def _narrow_opts(opts, spec, mapping, mode):
    o = dict(opts)
    o.pop("_allowed_cids", None)
    o.pop("extra_pool", None)
    allowed = []
    for k in ("search", "targets"):
        allowed.extend(_concrete(map_list(spec.get(k), mapping)))
    if spec.get("op") in ("activate", "trigger") and spec.get("target"):
        allowed.append(map_cid(spec.get("target"), mapping))
    if allowed:
        o["_allowed_cids"] = sorted(set(allowed))
    if spec.get("op") in ("activate", "trigger") and spec.get("materials"):
        o["extra_pool"] = [map_cid(spec.get("target"), mapping)]
    return o


def _apply_pending(s0, pool, spec, opts, mapping, pend):
    out = []
    for idx, p, act, src in pend:
        if not _spec_matches_pending(spec, p, mapping):
            continue
        o = _narrow_opts(opts, spec, mapping, "trigger")
        for ns in FA.apply_action_formal(s0, pool, p["cid"], act, src, o,
                                         pending_idx=idx,
                                         trigger_event=p.get("event")):
            if _result_matches(ns, spec, mapping):
                out.append((ns, "trigger:%s:%s" % (p["cid"], p.get("eid"))))
    return out


def _apply_nonpending(s0, pool, spec, opts, mapping):
    op = spec.get("op")
    card = map_cid(spec.get("card"), mapping)
    if op == "normal_summon":
        if s0["field"].get(card, 0) > 0 and s0["hand"].get(card, 0) == 0:
            return [(s0, "skip_normal:%d" % card)]
        out = []
        for ns in FA.normal_summon_formal(s0, pool, card, opts):
            if _result_matches(ns, spec, mapping):
                out.append((ns, "normal:%d" % card))
        return out
    if op in ("activate", "trigger"):
        eid = spec.get("effect")
        out = []
        for act in pool.actions(card):
            if act.get("eid") != eid:
                continue
            o = _narrow_opts(opts, spec, mapping, "action")
            for src in FR._src_zones(s0, card, act):
                if not FR._action_available(s0, pool, card, act, src, o):
                    continue
                for ns in FA.apply_action_formal(s0, pool, card, act, src, o):
                    if _result_matches(ns, spec, mapping):
                        out.append((ns, "action:%d:%s" % (card, eid)))
        return out
    if op and op.endswith("_summon"):
        kind = op[:-7]
        tgt = map_cid(spec.get("target"), mapping)
        o = _narrow_opts(opts, spec, mapping, "extra")
        o["extra_pool"] = [tgt]
        out = []
        for mv in FM.expand_formal(s0, pool, o):
            if mv[0] != "extra" or mv[1] != kind or mv[2] != tgt:
                continue
            for ns in FM.apply_move_formal(s0, pool, mv, o):
                if _result_matches(ns, spec, mapping):
                    out.append((ns, "%s:%d" % (kind, tgt)))
        return out
    return []


def apply_spec(s0, pool, spec, opts, mapping):
    pend = FM._legal_pending(s0, pool, opts)
    out = _apply_pending(s0, pool, spec, opts, mapping, pend)
    if out:
        return out
    if pend:
        return []
    return _apply_nonpending(s0, pool, spec, opts, mapping)
