"""AST lock and effect builders for virtual starters A-D."""
from experiments.circular_v2.r23 import identity as ID

ARCH = 0x7777


def _filt(**kw):
    f = {"type_groups": [], "race_groups": [], "attr_groups": [],
         "setcards": [], "codes": [], "not_codes": [], "negated": [],
         "level_min": None, "level_max": None, "level_eq": None,
         "rank_min": None, "rank_max": None, "rank_eq": None,
         "link_min": None, "link_max": None, "link_eq": None,
         "attack_min": None, "attack_max": None, "attack_eq": None,
         "defense_min": None, "defense_max": None, "defense_eq": None,
         "tuner": None, "faceup": None, "locations": [], "abilities": [],
         "raw": []}
    f.update(kw)
    return f


def _lock(vid, kind, fn_name, ast):
    return {"card": vid, "effect": "e1@activate", "kind": kind,
            "code": "EFFECT_CANNOT_SPECIAL_SUMMON" if kind ==
            "cannot_special_summon" else "EFFECT_CANNOT_ACTIVATE",
            "fn_name": fn_name, "fn": ast, "turn": True, "serial": True,
            "span": 1, "owner_effect": "e1", "resolved_on_action": True}


def _ret(expr):
    return {"node": "FunctionDef", "params": ["e", "c"], "span": 1,
            "body": {"node": "Block", "body": [{"node": "ReturnStep",
                     "span": 2, "values": [expr]}]}, "role": "handler"}


def _not_setcard():
    return _ret({"node": "UnOp", "op": "not", "operand": {
        "node": "Invoke", "rt_det": True, "obj": {"node": "Name", "id": "c"},
        "method": "IsSetCard", "args": [{"node": "Lit", "value": ARCH}]}})


def _nonarch_monster():
    return _ret({"node": "BinOp", "op": "and", "lhs": {
        "node": "Invoke", "rt_det": True, "obj": {"node": "Name", "id": "c"},
        "method": "IsType", "args": [{"node": "ConstRef",
                                      "name": "TYPE_MONSTER"}]},
        "rhs": {"node": "UnOp", "op": "not", "operand": {
            "node": "Invoke", "rt_det": True,
            "obj": {"node": "Name", "id": "c"}, "method": "IsSetCard",
            "args": [{"node": "Lit", "value": ARCH}]}}})


def _search_arch():
    return {"kind": "search", "filter": _filt(setcards=[ARCH]),
            "zones": ["deck"], "owner": "self", "count": 1, "alt": None,
            "to": "hand", "text_fallback": True}


def _self():
    return [{"kind": "self_summon", "filter": {}, "owner": "self",
             "count": 1, "alt": None, "from_self": True,
             "activation_zones": ["hand"]}]


def _summon_deck():
    return {"kind": "summon", "filter": _filt(setcards=[ARCH]),
            "zones": ["deck"], "owner": "self", "count": 1, "alt": None,
            "to": "mzone", "text_fallback": True}


def _eff(vid, eid, kind, zones, supplies, demands=None, locks=None,
         trigger=False, events=None, active=True, hopt=None):
    return {"card": vid, "eid": eid, "kind": kind, "types": [], "ranges": [],
            "categories": [], "count_limit": None, "hopt_key": hopt,
            "mandatory": False, "zones": list(zones),
            "trigger_events": list(events or ()),
            "trigger_subject_self": trigger, "trigger_cond_name": None,
            "trigger_filter": None, "trigger_exclude_self": False,
            "trigger_min_count": 1, "active": active,
            "passive": not active, "trigger_like": trigger,
            "trap_activation": False, "needs_prior_set": False,
            "demands": list(demands or ()), "conditions": [],
            "supplies": list(supplies), "locks": list(locks or ()),
            "capabilities": [], "unmodeled": [], "status": "ok",
            "spans": []}
