"""Recover filter functions directly from V2 handler ASTs when index filters miss."""
import json
from functools import lru_cache

from experiments.circular_v2.r12 import v2_ast as A

from . import filter_parse as FP
from . import filters as F

_CALLS = ("SelectTarget", "SelectMatchingCard", "IsExistingTarget",
          "IsExistingMatchingCard", "GetMatchingGroup", "GetMatchingGroupCount")
_SELECT_FIRST = {"SelectTarget", "SelectMatchingCard"}


def _handler_fns(funcs, aliases, eff, depth=0, seen=None):
    seen = set() if seen is None else seen
    out = []
    for ref in (eff.get("handlers") or {}).values():
        r = str(ref)[3:] if str(ref).startswith("fn/") else str(ref)
        fn = funcs.get(r)
        if not isinstance(fn, dict) or id(fn) in seen:
            continue
        seen.add(id(fn))
        out.append(fn)
    return out


def _calls_in(fn):
    out = []
    stack = [fn.get("body")]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("node") == "Call":
                cal = x.get("callee") or {}
                d = A.dotted(cal) or ""
                nm = d.split(".")[-1] if d else ""
                if nm in _CALLS:
                    out.append((nm, x.get("args") or [], x.get("span")))
            stack.extend(v for k, v in x.items() if k not in ("node", "span"))
        elif isinstance(x, list):
            stack.extend(x)
    return out


def _zones(args, name):
    from .action_fields import zones
    idxs = (3, 4) if name in _SELECT_FIRST else (2, 3)
    locs = []
    for i in idxs:
        if i < len(args):
            locs.extend(A.const_names([args[i]]))
    return zones(locs)


@lru_cache(maxsize=20000)
def call_filters(cid, eid):
    doc, funcs, aliases = FP.document(int(cid))
    if not funcs:
        return ()
    row = None
    card = []
    from . import cards as C
    eff = C.effect(int(cid), eid) or {}
    fns = _handler_fns(funcs, aliases, eff)
    out = []
    for fn in fns:
        for name, args, span in _calls_in(fn):
            if not args:
                continue
            farg = args[1] if name in _SELECT_FIRST and len(args) > 1 else args[0]
            f = FP.analyze_expr(farg, funcs, aliases)
            if F.is_empty(f) and not f.get("unmodeled"):
                continue
            out.append({"call": name, "zones": _zones(args, name),
                        "filter": f, "span": span,
                        "targeting": name in _SELECT_FIRST})
    return tuple(out)


def merge_filter(base, extra):
    if not extra or F.is_empty(extra):
        return base or {}
    base = dict(base or {})
    for k in ("type_groups", "race_groups", "attr_groups", "setcards",
              "codes", "not_codes", "abilities", "locations"):
        if extra.get(k):
            base[k] = list(base.get(k) or [])
            for x in extra[k]:
                if x not in base[k]:
                    base[k].append(x)
    for k in ("level_min", "level_max", "rank_min", "rank_max", "link_min",
              "link_max", "attack_min", "attack_max", "defense_min",
              "defense_max"):
        if extra.get(k) is not None:
            cur = base.get(k)
            base[k] = (max(cur, extra[k]) if k.endswith("_min")
                       else min(cur, extra[k])) if cur is not None else extra[k]
    for k in ("level_eq", "rank_eq", "link_eq", "tuner", "wrapped"):
        if extra.get(k) is not None and base.get(k) is None:
            base[k] = extra[k]
    if extra.get("negated"):
        base["negated"] = list(base.get("negated") or []) + list(extra["negated"])
    if extra.get("or_groups"):
        base["or_groups"] = list(base.get("or_groups") or []) + list(extra["or_groups"])
    if extra.get("unmodeled"):
        base["unmodeled"] = list(base.get("unmodeled") or []) + list(extra["unmodeled"])
    return base


def enrich(cid, eid, action):
    """Attach handler-level filter constraints missing from the index."""
    calls = call_filters(int(cid), eid)
    if not calls:
        return action, []
    notes = []
    for group in ("R", "C", "E"):
        for cl in action.get(group) or ():
            if group in ("R", "C") and cl.get("zones"):
                zs = set(cl["zones"])
                cands = [c for c in calls if set(c["zones"]) & zs]
            elif group == "E" and cl.get("k") == "move" and cl.get("from"):
                zs = set(cl["from"])
                cands = [c for c in calls if set(c["zones"]) & zs]
            else:
                continue
            uniq = []
            for c in cands:
                sig = json.dumps(c["filter"], sort_keys=True)
                if sig not in [json.dumps(u["filter"], sort_keys=True) for u in uniq]:
                    uniq.append(c)
            if len(uniq) != 1:
                if len(uniq) > 1:
                    notes.append("ambiguous_filter:" + cl.get("k", ""))
                continue
            cands = uniq
            cur = cl.get("filter") or {}
            merged = merge_filter(cur, cands[0]["filter"])
            if merged != cur:
                cl["filter"] = merged
                cl["filter_source"] = {"call": cands[0]["call"],
                                       "span": cands[0]["span"],
                                       "rule": "v2_handler_filter"}
                notes.append("filter_enriched:" + cands[0]["call"])
    return action, notes
