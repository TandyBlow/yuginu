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
               "removed": 0x20, "mzone": 0x04, "emz": 0x04,
               "szone": 0x08}[zone]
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


from .v2_extra_filters import (_ATTR_BITS, _const_bits, _empty_filter,
                               _expr_to_filter, _filter_from_fn, _walk,
                               cost_attribute_hints, trigger_summary)
