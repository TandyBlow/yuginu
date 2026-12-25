"""AST helpers over V2 effect records for capability extraction."""
from experiments.circular_v2.r12 import v2_ast as A

_LOC_FIELDS = {"SelectTarget", "IsExistingTarget", "SelectMatchingCard",
               "IsExistingMatchingCard", "GetMatchingGroup", "GetFieldGroup",
               "GetFieldGroupCount", "GetMatchingGroupCount"}

_LIBS = None


def _libs():
    global _LIBS
    if _LIBS is None:
        import sqlite3
        from . import v2_db
        conn = sqlite3.connect(f"file:{v2_db.V2_DB}?mode=ro", uri=True)
        try:
            _LIBS = A.load_libs(conn)
        finally:
            conn.close()
    return _LIBS


def _args_text(call):
    out = []
    for a in call.get("args") or ():
        try:
            out.append(A.expr_const_text(a))
        except Exception:
            out.append("?")
    return out


def _new_state():
    return {"calls": [], "consts": set(), "filter_names": set(),
            "branchy": False, "helper_calls": 0, "helpers_traced": 0,
            "unresolved_helpers": [], "visited": set()}


def resolve_ref(doc, card_id, ref):
    if not ref:
        return None
    return A.resolve_fn(ref, doc.get("functions") or {}, _libs(),
                         card_id=card_id)


def _collect_fn(doc, card_id, fn, state, depth=0, follow_set=True):
    if fn is None or depth > 3:
        return
    key = id(fn)
    if key in state["visited"]:
        return
    state["visited"].add(key)
    body = fn.get("body")
    for n in A.walk(body):
        if not isinstance(n, dict):
            continue
        if n.get("node") == "ConstRef":
            state["consts"].add(str(n.get("name")))
        elif str(n.get("node", "")).startswith(("If", "Cond")):
            state["branchy"] = True
    for c in A.iter_calls(body):
        args = _args_text(c)
        state["calls"].append({"kind": c.get("kind"), "name": c.get("name"),
                               "dotted": c.get("dotted"), "args": args})
        for a in args:
            if "aux." in a or "Card." in a:
                state["filter_names"].add(a)
        if c.get("kind") == "method" and c.get("name") in (
                "SetOperation", "SetTarget", "SetCondition", "SetCost",
                "SetValue", "SetLabelObject"):
            ref = args[0] if args else None
            if ref and follow_set:
                _follow_ref(doc, card_id, ref, state, depth + 1, follow_set)
        elif c.get("kind") == "func":
            d = c.get("dotted") or c.get("name") or ""
            if d.startswith("c%d." % card_id) or d.startswith("s."):
                state["helper_calls"] += 1
                if _follow_ref(doc, card_id, d, state, depth + 1, follow_set):
                    state["helpers_traced"] += 1
                else:
                    state["unresolved_helpers"].append(d)


def _follow_ref(doc, card_id, ref, state, depth, follow_set=True):
    if ref.startswith("fn/"):
        ref = ref[3:]
    fn = resolve_ref(doc, card_id, ref)
    if fn is None:
        return False
    _collect_fn(doc, card_id, fn, state, depth, follow_set)
    return True


def _finish(state):
    state["consts"] = sorted(state["consts"])
    state["filter_names"] = sorted(state["filter_names"])
    state["call_names"] = sorted({c["name"] for c in state["calls"]
                                  if c.get("name")})
    state["target"] = target_info(state["calls"])
    state.pop("visited", None)
    return state


def analyze_effect(doc, card_id, record, follow_set=True):
    per = {}
    for hname, ref in (record.get("handlers") or {}).items():
        st = _new_state()
        _follow_ref(doc, card_id, ref, st, 0, follow_set)
        per[hname] = _finish(st)
    merged = _new_state()
    for st in per.values():
        merged["calls"].extend(st["calls"])
        merged["consts"].update(st["consts"])
        merged["filter_names"].update(st["filter_names"])
        merged["branchy"] = merged["branchy"] or st["branchy"]
        merged["helper_calls"] += st["helper_calls"]
        merged["helpers_traced"] += st["helpers_traced"]
        merged["unresolved_helpers"].extend(st["unresolved_helpers"])
    merged = _finish(merged)
    merged["handlers"] = per
    return merged


def _split_locs(s):
    return [x for x in str(s or "").replace("(", " ").replace(")", " ")
            .replace("+", " ").split() if x.startswith("LOCATION_")]


def _side(s, o, player=""):
    s, o = str(s or ""), str(o or "")
    if "1-tp" in player:
        return "opponent"
    has_s, has_o = "LOCATION_" in s, "LOCATION_" in o
    if has_o and not has_s:
        return "opponent"
    if has_s and not has_o:
        return "self"
    if has_s and has_o:
        return "either"
    return "unknown"


def _side_from_args(name, args):
    if name in ("SelectTarget", "SelectMatchingCard") and len(args) >= 5:
        return _side(args[3], args[4], args[2])
    if name in ("IsExistingTarget", "IsExistingMatchingCard") \
            and len(args) >= 4:
        return _side(args[2], args[3], args[1])
    if name in ("GetMatchingGroup", "GetMatchingGroupCount") \
            and len(args) >= 4:
        return _side(args[2], args[3], args[1])
    if name in ("GetFieldGroup", "GetFieldGroupCount") and len(args) >= 3:
        return _side(args[1], args[2], args[0])
    return "unknown"


def target_info(calls):
    sides, locs, mins, maxs, all_flag = [], set(), [], [], False
    for c in calls:
        name = c.get("name")
        if name not in _LOC_FIELDS:
            continue
        args = c.get("args") or []
        side = _side_from_args(name, args)
        if side != "unknown":
            sides.append(side)
        for a in args:
            locs.update(_split_locs(a))
        if name in ("SelectTarget", "SelectMatchingCard") and len(args) >= 7:
            try:
                mins.append(int(args[5]))
                maxs.append(int(args[6]))
            except Exception:
                pass
        if "GetFieldGroup" in str(name) or "GetMatchingGroup" in str(name):
            all_flag = True
    side = "unknown"
    if "opponent" in sides and "self" not in sides:
        side = "opponent"
    elif "self" in sides and "opponent" not in sides:
        side = "self"
    elif "either" in sides:
        side = "either"
    scope = "single"
    if all_flag:
        scope = "all"
    elif maxs and max(maxs) > 1:
        scope = "multi"
    return {"side": side, "locations": sorted(locs), "min": mins,
            "max": maxs, "scope": scope}
