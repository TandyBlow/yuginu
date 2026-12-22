"""V2 static-analysis probe: what can be read without executing Lua."""
from collections import Counter
import json
import sqlite3
from pathlib import Path

from ..card_data import NINE_PATHS

SEARCH_MARKERS = ("SelectMatchingCard", "IsExistingMatchingCard", "GetFieldGroup",
                  "SelectCard", "GetDeck", "GetFieldCard", "GetLocationCount")
LIMIT_MARKERS = ("SetCountLimit", "SetCountLimitEx", "IsOneEffectActivated",
                 "GetFlagEffect")
RUNTIME_MARKERS = SEARCH_MARKERS + ("GetCurrentChain", "IsPlayerAffectedByEffect",
                                    "SelectEffect", "GetMatchingGroup")


def _walk(node, types, calls, consts, lits):
    if isinstance(node, dict):
        kind = node.get("node")
        if kind:
            types[kind] += 1
        if kind == "Call":
            cal = node.get("callee") or {}
            if cal.get("node") == "Field":
                obj = (cal.get("obj") or {}).get("id", "?")
                calls[f"{obj}.{cal.get('name')}"] += 1
            elif cal.get("node") == "Name":
                calls[cal.get("id", "?")] += 1
        elif kind == "Invoke":
            calls[f"self:{node.get('method')}"] += 1
        elif kind == "ConstRef":
            consts[node.get("name")] += 1
        elif kind == "Lit":
            val = node.get("value")
            if isinstance(val, int) and not isinstance(val, bool) and val >= 1000:
                lits[val] += 1
        for v in node.values():
            _walk(v, types, calls, consts, lits)
    elif isinstance(node, list):
        for v in node:
            _walk(v, types, calls, consts, lits)


def _known_card_ids(root, values):
    db = sqlite3.connect(f"file:{Path(root) / 'cards.cdb'}?mode=ro", uri=True)
    try:
        out = []
        for v in sorted(set(values)):
            row = db.execute("select 1 from datas where id=?", (v,)).fetchone()
            if row:
                out.append(v)
        return out
    finally:
        db.close()


def analyze_script(path, root=None):
    root = Path(root)
    db = sqlite3.connect(f"file:{root / 'script_model/_out/v2.sqlite3'}?mode=ro",
                         uri=True)
    try:
        row = db.execute("select status, json from v2_script where path=?",
                         (path,)).fetchone()
    finally:
        db.close()
    if row is None:
        return {"path": path, "found": False}
    status, js = row
    doc = json.loads(js)
    types, calls, consts, lits = Counter(), Counter(), Counter(), Counter()
    _walk(doc, types, calls, consts, lits)
    call_names = sorted(calls)
    return {
        "path": path, "found": True, "status": status,
        "source_sha256": (doc.get("source") or {}).get("sha256"),
        "effect_records": len(doc.get("effects") or []),
        "functions": len(doc.get("functions") or {}),
        "top_body_nodes": len(((doc.get("top_body") or {}).get("body") or [])),
        "node_types": dict(types.most_common(20)),
        "call_counts": dict(calls.most_common(30)),
        "const_counts": dict(consts.most_common(20)),
        "static_limits": [n for n in call_names if any(m in n for m in LIMIT_MARKERS)],
        "search_calls": [n for n in call_names if any(m in n for m in SEARCH_MARKERS)],
        "runtime_markers": [n for n in call_names if any(m in n for m in RUNTIME_MARKERS)],
        "literal_card_ids": _known_card_ids(root, lits.keys()),
        "unexplained_ids": len(doc.get("unexplained_ids") or []),
        "shared_slots": len(doc.get("shared_slots") or []),
    }


def static_probe(root, paths=None):
    root = Path(root)
    paths = sorted(paths or NINE_PATHS)
    scripts = {p: analyze_script(p, root) for p in paths}
    return {
        "scripts": scripts,
        "summary": {
            "scripts": len(scripts),
            "found": sum(1 for x in scripts.values() if x.get("found")),
            "effects": sum(x.get("effect_records", 0) for x in scripts.values()),
            "functions": sum(x.get("functions", 0) for x in scripts.values()),
            "with_static_limits": sum(1 for x in scripts.values() if x.get("static_limits")),
            "with_search_calls": sum(1 for x in scripts.values() if x.get("search_calls")),
        },
        "limits": (
            "Static V2 AST exposes effect records, function bodies, call/const inventories, "
            "SetCountLimit markers and literal card ids. Activation legality, target "
            "enumeration, deck contents and cross-card dependency edges still require "
            "runtime engine state; V2 does not replace ocgcore execution."),
    }
