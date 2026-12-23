"""Flatten Lua V2 EffectRecords (clone inheritance, attrs, events, kinds)."""
from . import v2_ast as A
from .v2_effects_sym import _sym, _code_values

_KIND_RULES = (
    ("EFFECT_TYPE_ACTIVATE", "activate"),
    ("EFFECT_TYPE_IGNITION", "ignition"),
    ("EFFECT_TYPE_QUICK_F", "quick_forced"),
    ("EFFECT_TYPE_QUICK_O", "quick"),
    ("EFFECT_TYPE_TRIGGER_F", "trigger_forced"),
    ("EFFECT_TYPE_TRIGGER_O", "trigger_optional"),
    ("EFFECT_TYPE_CONTINUOUS", "continuous"),
    ("EFFECT_TYPE_FIELD", "field"),
    ("EFFECT_TYPE_SINGLE", "single"),
)

_CODE_PREFIXES = ("EVENT_", "PHASE_", "EFFECT_SPSUMMON", "EFFECT_UPDATE_",
                  "EFFECT_CANNOT_", "EFFECT_NONTUNER", "EFFECT_EXTRA",
                  "EFFECT_TRAP_", "EFFECT_ADD_", "EFFECT_LIMIT_",
                  "EFFECT_DISABLE", "EFFECT_NEGATE", "EFFECT_ACTIVATE",
                  "EFFECT_SET_", "EFFECT_IGNORE", "EFFECT_CHANGE",
                  "EFFECT_REMOVE", "EFFECT_UNRELEASABLE", "EFFECT_UNITY")


def _apply_attrs(attrs, state, aliases):
    """Apply ordered AttrAction list onto effective attribute state."""
    for act in attrs or ():
        s = act.get("set")
        args = act.get("args") or ()
        ev = _code_values(args, aliases)
        if s == "SetType":
            state["types"] = [x for x in ev if isinstance(x, str)]
            state["types_pending"] = A.const_names(args)
        elif s == "SetCode":
            state["codes"] = [x for x in ev if x is not None]
        elif s == "SetRange":
            state["ranges"] = [x for x in ev if isinstance(x, str)]
        elif s == "SetProperty":
            state["properties"] = sorted(set(state.get("properties", [])) |
                                         {x for x in ev if isinstance(x, str)})
        elif s == "SetCategory":
            state["categories"] = sorted(set(state.get("categories", [])) |
                                         {x for x in ev if isinstance(x, str)})
        elif s == "SetTargetRange":
            state["target_range"] = [x for x in ev if x is not None]
        elif s == "SetCountLimit":
            ints = A.int_lits(args[:1])
            if ints:
                state["count_limit"] = int(ints[0])
            if len(args) > 1:
                state["count_limit_group"] = _sym(args[1], aliases)
        elif s == "SetLabel":
            ints = A.int_lits(args[:1])
            if ints:
                state["label"] = int(ints[0])
        elif s == "SetDescription":
            ints = A.int_lits(args)
            state["desc_idx"] = int(ints[-1]) if ints else (
                0 if "Stringid" in str(A.const_names(args)) or
                "Stringid" in A.expr_const_text(args[0]) else None)
        elif s in ("SetCondition", "SetCost", "SetTarget", "SetOperation",
                   "SetValue"):
            pass
    return state


def _kind_of(types):
    joined = "+".join(types or ())
    for needle, kind in _KIND_RULES:
        if needle in joined:
            return kind
    return "other"


def _mandatory_of(kind, types):
    joined = "+".join(types or ())
    if "QUICK_F" in joined or "TRIGGER_F" in joined:
        return True
    if kind in ("trigger_forced", "quick_forced"):
        return True
    if kind in ("trigger_optional", "quick", "ignition", "activate"):
        return False
    return None


def flatten_effects(doc, card_id=None):
    """Return effective EffectRecord dicts with clone-inherited attributes."""
    aliases = A._getid_aliases(doc, card_id or doc.get("card_id") or 0)
    raw = [e for e in (doc.get("effects") or ())
           if isinstance(e, dict) and e.get("node_id")]
    by_id = {}
    for e in raw:
        by_id.setdefault(e.get("node_id"), e)

    def build(e, stack):
        nid = e.get("node_id")
        if nid in stack:
            return None
        base = None
        if e.get("origin") == "clone":
            ref = A.dotted(e.get("clone_of")) or (
                (e.get("clone_of") or {}).get("id")
                if isinstance(e.get("clone_of"), dict) else None)
            if ref in by_id:
                base = build(by_id[ref], stack | {nid})
        state = {}
        handlers = {}
        op_info = []
        register = []
        if base:
            state = {k: (list(v) if isinstance(v, list) else v)
                     for k, v in base["state"].items()}
            handlers = dict(base["handlers"])
            op_info = list(base["op_info"])
            register = list(base["register"])
        _apply_attrs(e.get("attrs"), state, aliases)
        handlers.update(e.get("handlers") or {})
        op_info.extend(e.get("op_info") or ())
        register.extend(e.get("register") or ())
        return {"record": e, "state": state, "handlers": handlers,
                "op_info": op_info, "register": register, "base": base}

    out = []
    for e in raw:
        built = build(e, set())
        if not built:
            continue
        st = built["state"]
        types = list(st.get("types") or st.get("types_pending") or ())
        codes = [c for c in (st.get("codes") or ()) if c is not None]
        event_codes = [c for c in codes if isinstance(c, str) and (
            c.startswith("EVENT_") or c.startswith("PHASE_"))]
        special_codes = [c for c in codes if isinstance(c, str) and
                         c.startswith("EFFECT_")]
        cats = sorted(set(st.get("categories") or []) |
                      {c for o in built["op_info"]
                       for c in (o.get("categories") or ())})
        kind = _kind_of(types)
        rec = built["record"]
        out.append({
            "card_id": int(card_id or doc.get("card_id") or 0),
            "effect_id": rec.get("node_id"),
            "origin": rec.get("origin"),
            "clone_of": A.dotted(rec.get("clone_of")) if rec.get("clone_of") else None,
            "span": rec.get("span"),
            "lua_span": rec.get("span"),
            "types": types,
            "kind": kind,
            "mandatory": _mandatory_of(kind, types),
            "event_codes": event_codes,
            "special_codes": special_codes,
            "codes": [c for c in codes if isinstance(c, str)],
            "ranges": list(st.get("ranges") or ()),
            "target_range": list(st.get("target_range") or ()),
            "properties": list(st.get("properties") or ()),
            "categories": cats,
            "count_limit": st.get("count_limit"),
            "count_limit_group": st.get("count_limit_group"),
            "label": st.get("label"),
            "desc_idx": st.get("desc_idx"),
            "handlers": built["handlers"],
            "op_info": built["op_info"],
            "register": built["register"],
        })
    return out, aliases
