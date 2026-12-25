"""Filter AST entry points over Lua V2 function expressions."""
import json
import sqlite3

from experiments.circular_v2.r12 import v2_ast as A
from experiments.circular_v2.r25 import v2_db as DB

from . import filter_scan as S

_CONSTS = None
_CONN = None


def conn():
    global _CONN
    if _CONN is None:
        _CONN = sqlite3.connect(f"file:{DB.V2_DB}?mode=ro", uri=True)
    return _CONN


def consts():
    global _CONSTS
    if _CONSTS is None:
        from experiments.circular_v2.r12 import v2_filters_parse as VP
        _CONSTS = VP.load_constants(conn())
    return _CONSTS


def empty():
    return S.empty()


def is_empty(f):
    return S.is_empty(f)


def document(card_id):
    """Return (doc, functions, aliases) for one V2 script."""
    row = conn().execute(
        "select json from v2_script where path like ?",
        ("%%c%d.lua" % int(card_id),)).fetchone()
    if not row:
        return None, {}, {}
    doc = json.loads(row[0])
    funcs = doc.get("functions") or {}
    aliases = A._getid_aliases(doc, int(card_id))
    return doc, funcs, aliases


def analyze_expr(expr, doc_functions, aliases=None, depth=0):
    f = empty()
    if expr is None or depth > 4:
        return f
    if isinstance(expr, dict):
        d = A.dotted(expr)
        if d and d not in ("aux.TRUE", "aux.FALSE"):
            if d.startswith("Card."):
                S.scan({"node": "Invoke", "method": d.split(".", 1)[1],
                        "args": []}, f, False, aliases, consts())
                return f
            fn = (doc_functions or {}).get(d)
            if isinstance(fn, dict):
                return analyze_fn(fn, doc_functions, aliases, depth + 1)
            if d.endswith((".mfilter", ".matfilter")):
                f["unmodeled"].append("unresolved_filter:" + d)
            return f
        if expr.get("node") == "Field":
            return analyze_expr({"node": "Name", "id": A.dotted(expr)},
                                doc_functions, aliases, depth + 1)
        S.scan(expr, f, False, aliases, consts())
    return f


def analyze_fn(fn, doc_functions, aliases=None, depth=0):
    f = empty()
    if not isinstance(fn, dict):
        return f
    S.scan(fn.get("body"), f, False, aliases, consts())
    return f


def analyze_ref(ref, card_id=None, depth=0):
    """Resolve a filter function ref (e.g. 's.thfilter') for a card."""
    _, funcs, aliases = document(card_id) if card_id else (None, {}, {})
    if not funcs:
        return {}
    if ref.startswith("fn/"):
        ref = ref[3:]
    fn = funcs.get(ref)
    return analyze_fn(fn, funcs, aliases) if isinstance(fn, dict) else {}


def filter_from_spec(filt):
    """Normalize an R12-index filter dict into our filter shape."""
    if not isinstance(filt, dict):
        return empty()
    out = empty()
    for k in ("type_groups", "race_groups", "attr_groups", "setcards",
              "codes", "not_codes", "abilities", "locations", "level_min",
              "level_max", "level_eq", "rank_min", "rank_max", "rank_eq",
              "link_min", "link_max", "link_eq", "attack_min", "attack_max",
              "defense_min", "defense_max", "tuner", "faceup", "negated"):
        if k in filt:
            out[k] = filt[k]
    out["unmodeled"] = list(filt.get("unmodeled") or [])
    return out
