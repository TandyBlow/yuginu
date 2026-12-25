"""Parse summon procedures (aux.Add*Procedure) from Lua V2 or raw Lua."""
import re
from functools import lru_cache

from experiments.circular_v2.r12 import v2_ast as A

from . import cards as C
from . import filter_parse as FP
from . import filters as F
from .procedure_v2 import parse_v2 as _parse_v2

_PROC_KEYS = ("Procedure", "FusionProc", "RitualProc")
_NONE = {"node": "Lit", "value": None}


def _calls(doc):
    out = []
    stack = [doc.get("top_body")]
    stack += [fn.get("body") for fn in (doc.get("functions") or {}).values()
              if isinstance(fn, dict)]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("node") in ("Call", "Invoke"):
                cal = x.get("callee") or {}
                nm = A.dotted(cal) if isinstance(cal, dict) else None
                if nm and nm.startswith("aux.") and any(k in nm for k in _PROC_KEYS):
                    out.append((nm[4:], x.get("args") or [], x.get("span")))
            stack.extend(v for k, v in x.items() if k not in ("node", "span"))
        elif isinstance(x, list):
            stack.extend(x)
    return out


def _lit(x):
    if isinstance(x, dict) and x.get("node") == "Lit":
        return x.get("value")
    return None


def _is_none(x):
    return x is None or _lit(x) is None


def _filter(x, funcs, aliases):
    return FP.analyze_expr(x, funcs, aliases)


def _fsum(x, funcs, aliases):
    f = _filter(x, funcs, aliases)
    return f


def _raw_filter(text):
    f = F.empty()
    for m in re.findall(r"Card\.(Is\w+)\s*,?\s*([A-Za-z0-9_]+)?", text or ""):
        method, val = m
        code = "Card." + method
        expr = {"node": "Invoke", "method": method, "args": []}
        if val and re.match(r"^(TYPE_|RACE_|ATTRIBUTE_)", val):
            expr["args"] = [{"node": "ConstRef", "name": val}]
        elif val and val.isdigit():
            expr["args"] = [{"node": "Lit", "value": int(val)}]
        from . import filter_scan as S
        S.scan(expr, f, False, None, FP.consts())
    return f


def _parse_raw(cid, text):
    for m in re.finditer(r"aux\.(Add\w*(?:Procedure|Proc)\w*)\s*\(([^\n]*)\)", text):
        method, argtext = m.group(1), m.group(2)
        args = [a.strip() for a in re.split(r",(?![^()]*\))", argtext)]
        if method == "AddLinkProcedure" and len(args) >= 3:
            return {"kind": "link", "filter": _raw_filter(args[1]),
                    "min": _int(args[2]), "max": _int(args[3]) if len(args) > 3 else None,
                    "unmodeled": ["raw_lua_procedure"]}
        if method == "AddXyzProcedure" and len(args) >= 4:
            return {"kind": "xyz", "filter": _raw_filter(args[1]),
                    "level": _int(args[2]), "count": _int(args[3]),
                    "unmodeled": ["raw_lua_procedure"]}
        if method == "AddSynchroProcedure" and len(args) >= 4:
            f = F.empty()
            f["wrapped"] = "nontuner"
            inner = re.search(r"NonTuner\(([^)]*)\)", args[2])
            if inner:
                f = _raw_filter(inner.group(1))
                f["wrapped"] = "nontuner"
            return {"kind": "synchro", "filter": F.empty(),
                    "non_tuner_filter": f, "non_tuner_min": _int(args[3]) or 1,
                    "unmodeled": ["raw_lua_procedure"]}
        if method == "AddFusionProcFun2" and len(args) >= 4:
            return {"kind": "fusion", "allow_same": args[3].lower() == "true",
                    "parts": [{"filter": _raw_filter(args[1]), "count": 1},
                              {"filter": _raw_filter(args[2]), "count": 1}],
                    "unmodeled": ["raw_lua_procedure"]}
    return None


def _int(s):
    m = re.search(r"\d+", s or "")
    return int(m.group(0)) if m else None


@lru_cache(maxsize=20000)
def procedure(cid):
    cid = int(cid)
    doc, funcs, aliases = FP.document(cid)
    if doc is not None:
        calls = _calls(doc)
        if calls:
            method, args, span = calls[0]
            spec = _parse_v2(method, args, funcs, aliases)
            spec.update({"card": cid, "method": "aux." + method,
                         "source": "v2_ast", "span": span})
            return spec
    text = C.raw_lua(cid)
    if text:
        spec = _parse_raw(cid, text)
        if spec:
            spec.update({"card": cid, "source": "raw_lua"})
            return spec
    return {"card": cid, "kind": "none", "source": None, "unmodeled": []}


def has_procedure(cid):
    return procedure(cid).get("kind") not in (None, "none")
