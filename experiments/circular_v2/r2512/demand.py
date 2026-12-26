"""Non-dominated route-template demand comparison and selection."""
from experiments.circular_v2.r25112 import constants as K

WANT_CAPS = ("effective_terminal_any", "caesar_2mat", "desirae_equip_seq",
             "desirae_negate_two", "rextremende_immune")


def _dict_le(a, b):
    """True when integer demand map a <= b on every key."""
    for k, v in (a or {}).items():
        if int(v) > int((b or {}).get(k, 0)):
            return False
    return True


def _locks(tpl):
    out = set()
    for x in tpl.get("locks") or ():
        out.add(str(x.get("kind") if isinstance(x, dict) else x))
    return out


def _resource_score(tpl):
    caps = set(tpl.get("caps") or ())
    return len(caps & {"grave_usable_resource", "next_turn_resource",
                       "normal_unused", "no_extra_component_cost"})


def dominates(a, b):
    """Resource-demand partial order: fewer needs and more capabilities."""
    if any(int(a["hand_req"][i]) > int(b["hand_req"][i]) for i in range(K.N)):
        return False
    if int(a.get("filler_req", 0)) > int(b.get("filler_req", 0)):
        return False
    if not _dict_le(a.get("deck_req"), b.get("deck_req")):
        return False
    if not _dict_le(a.get("extra_req"), b.get("extra_req")):
        return False
    if bool(a.get("normal_used")) and not bool(b.get("normal_used")):
        return False
    if not set(b.get("caps") or ()) <= set(a.get("caps") or ()):
        return False
    if not _locks(a) <= _locks(b):
        return False
    if _resource_score(a) < _resource_score(b):
        return False
    strict = (
        any(int(a["hand_req"][i]) < int(b["hand_req"][i])
            for i in range(K.N)) or
        int(a.get("filler_req", 0)) < int(b.get("filler_req", 0)) or
        any(int(v) < int((b.get("deck_req") or {}).get(k, 0))
            for k, v in (a.get("deck_req") or {}).items()) or
        any(int(v) < int((b.get("extra_req") or {}).get(k, 0))
            for k, v in (a.get("extra_req") or {}).items()) or
        (bool(b.get("normal_used")) and not bool(a.get("normal_used"))) or
        set(a.get("caps") or ()) > set(b.get("caps") or ()) or
        _locks(a) < _locks(b) or
        _resource_score(a) > _resource_score(b))
    return strict


def _sig(tpl):
    return (tuple(int(x) for x in tpl["hand_req"]),
            int(tpl.get("filler_req", 0)),
            tuple(sorted((int(k), int(v)) for k, v in
                         (tpl.get("deck_req") or {}).items())),
            tuple(sorted((int(k), int(v)) for k, v in
                         (tpl.get("extra_req") or {}).items())),
            bool(tpl.get("normal_used")),
            tuple(sorted(_locks(tpl))),
            tuple(sorted(tpl.get("caps") or ())))


def dedupe_templates(tpls):
    """Keep the shallowest state for each exact demand signature."""
    best = {}
    for st, tpl in tpls:
        key = _sig(tpl)
        prev = best.get(key)
        if prev is None or int(tpl.get("depth", 999)) < int(
                prev[1].get("depth", 999)):
            best[key] = (st, tpl)
    return list(best.values())


def non_dominated(tpls_by_cap):
    """Per-cap Pareto-minimal templates keyed by demand signature."""
    out = {}
    for cap, items in tpls_by_cap.items():
        keep = []
        for st, tpl in items:
            if any(dominates(o[1], tpl) for o in items if o is not (st, tpl)):
                continue
            keep.append((st, tpl))
        out[cap] = keep
    return out


def templates_for_cap(states, compile_fn, caps=None):
    """Compile all terminal states and bucket by capability."""
    caps = set(caps or WANT_CAPS)
    by_cap = {}
    for st in states:
        if not st.get("steps"):
            continue
        tpl = compile_fn(st)
        if tpl is None:
            continue
        for c in set(tpl.get("caps") or ()) & caps:
            by_cap.setdefault(c, []).append((st, tpl))
    return by_cap
