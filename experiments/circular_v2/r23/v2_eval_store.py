"""Minimal evaluator for V2 AST condition/filter/target functions."""
import json
import sqlite3
import threading

from . import paths, identity as ID

_LOCK = threading.Lock()
_CACHE = {}
_UNKNOWN = object()


def _consts(v2):
    k = "consts"
    if k in _CACHE:
        return _CACHE[k]
    out = {}
    row = v2_script(v2, "script/constant.lua")
    if row:
        doc = json.loads(row)
        for n in _walk(doc.get("top_body")):
            if n.get("node") == "Assign":
                tgs, vls = n.get("targets") or [], n.get("values") or []
                if len(tgs) == 1 and len(vls) == 1 and \
                        tgs[0].get("node") == "Name" and \
                        vls[0].get("node") == "Lit" and \
                        isinstance(vls[0].get("value"), int):
                    out[tgs[0]["id"]] = vls[0]["value"]
    _CACHE[k] = out
    return out


def _conn():
    if "conn" not in _CACHE:
        _CACHE["conn"] = sqlite3.connect(f"file:{paths.V2_SCRIPT_DB}?mode=ro",
                                         uri=True)
    return _CACHE["conn"]


def v2_script(conn, path):
    row = conn.execute("select json from v2_script where path=?",
                       (path,)).fetchone()
    return row[0] if row else None


def raw_doc(cid):
    key = ("doc", int(cid))
    if key not in _CACHE:
        txt = v2_script(_conn(), f"script/c{int(cid)}.lua")
        _CACHE[key] = json.loads(txt) if txt else None
    return _CACHE[key]


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def resolve_fn(doc, expr, cid):
    if not isinstance(expr, dict):
        return None
    n = expr.get("node")
    if n == "Field":
        obj, name = expr.get("obj"), expr.get("name")
        if isinstance(obj, dict) and obj.get("node") == "Name":
            base = obj.get("id")
            fns = doc.get("functions") or {}
            return fns.get(f"{base}.{name}") or fns.get(f"c{cid}.{name}") \
                or fns.get(name)
    if n == "Name":
        fns = doc.get("functions") or {}
        nm = expr.get("id")
        return fns.get(nm) or fns.get(f"c{cid}.{nm}")
    if n == "FuncLit":
        return expr
    return None


class Ctx:
    def __init__(self, cid, state=None, event_idents=None, viewer=0,
                 handler=None, candidate=None, cand_zone=None):
        self.cid = int(cid)
        self.doc = raw_doc(cid) or {}
        self.consts = _consts(_conn())
        self.state = state or {}
        self.event_idents = list(event_idents or [])
        self.viewer = int(viewer)
        self.handler = int(handler if handler is not None else cid)
        self.candidate = candidate
        self.cand_zone = cand_zone

    def const(self, name):
        return self.consts.get(name)


def _num(v):
    return type(v) is int or type(v) is float


def _truth(v):
    if v is _UNKNOWN:
        return _UNKNOWN
    if v is None:
        return False
    return bool(v)
